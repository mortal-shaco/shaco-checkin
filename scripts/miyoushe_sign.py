#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 米游社游戏签到
# cron: 11 8 * * *
#
# 来源：zyhqwq/sign-myself mihoyo/miyoushe_sign.py（MIT）
# 参考同仓 miyoushe_debug.py（只读诊断，不并入定时任务）
# 与 miyoushe_qr_login.py（本地扫码取 Cookie，非定时任务；仅用于参数获取说明）
#
# MIT License
#
# Copyright (c) zyhqwq / sign-myself contributors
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
"""
米游社游戏签到（青龙独立维护版）

功能清点（相对上游 miyoushe_sign.py）：
- 使用 Cookie / stoken 刷新 cookie_token
- 查询绑定角色，仅为已绑定角色签到
- 原神 / 崩坏:星穹铁道 / 绝区零 月卡签到福利
- 可选 MIYOUSHE_ONLY 按 game_biz 过滤
- 明确不做社区米游币签到（上游已说明第三方接口被封禁）

未合并（非同一时机的定时账号任务）：
- miyoushe_qr_login.py：本地扫码登录写文件
- miyoushe_debug.py：本地只读诊断

维护改动：
- 去掉私有 notify 依赖与仓库相对路径；标准库 HTTP 实现
- 多账号改为每行一个 Cookie；任一账号失败整体非零退出
- MIYOUSHE_DRY_RUN 完全断网预演、青龙通知、时间轴日志与 TASK_SUMMARY

环境变量：
  MIYOUSHE_COOKIE      必填。每行一个账号 Cookie（可含 stoken 或网页 cookie_token）
  MIYOUSHE_DEVICE_ID   可选。Cookie 未含 device_id 时的设备 ID 回退
  MIYOUSHE_ONLY        可选。仅签指定 game_biz，逗号分隔，如 hk4e_cn,hkrpg_cn,nap_cn
  MIYOUSHE_TIMEOUT     可选。单次 HTTP 超时秒数，默认 15
  MIYOUSHE_GAME_GAP    可选。同账号游戏间间隔秒数，默认 3（断网预演不睡眠）
  MIYOUSHE_ACCOUNT_GAP 可选。账号间隔秒数，默认 2
  MIYOUSHE_DRY_RUN     1/true/yes/on 开启完全断网预演
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR 见通知策略
"""

from __future__ import annotations

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from dataclasses import dataclass, field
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

import fnmatch
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "132658a551b47b61"
TASK_NAME = "米游社游戏签到"
SCRIPT_FILENAME = "miyoushe_sign.py"

PASSPORT_API = "https://passport-api.mihoyo.com"
TAKUMI_API = "https://api-takumi.mihoyo.com"
NAP_API = "https://act-nap-api.mihoyo.com"
BINDING_URL = TAKUMI_API + "/binding/api/getUserGameRolesByCookie"

GAMES = [
    {
        "biz": "hk4e_cn",
        "name": "原神",
        "act_id": "e202311201442471",
        "signgame": "hk4e",
        "base": TAKUMI_API,
        "sub": "",
    },
    {
        "biz": "hkrpg_cn",
        "name": "崩坏:星穹铁道",
        "act_id": "e202304121516551",
        "signgame": "",
        "base": TAKUMI_API,
        "sub": "",
    },
    {
        "biz": "nap_cn",
        "name": "绝区零",
        "act_id": "e202406242138391",
        "signgame": "zzz",
        "base": NAP_API,
        "sub": "/zzz",
    },
    {"biz":"bh3_cn","name":"崩坏3","act_id":"e202306201626331",
     "signgame":"","base":TAKUMI_API,"sub":""},
]

DS_SALT_WEB = "G1ktdwFL4IyGkHuuWSmz0wUe9Db9scyK"
LOGIN_INVALID = frozenset((-100, -101, 10001, 1008, 10103, 10104))
ALREADY_SIGNED = -5003
CAPTCHA = 1034
MAX_RESPONSE_BYTES = 512 * 1024
DEFAULT_TIMEOUT = 15
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
BEIJING = timezone(timedelta(hours=8), "Asia/Shanghai")
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
SECRETS: List[str] = []
_DEVICE: Optional[str] = None


def now_beijing() -> datetime:
    return datetime.now(BEIJING)


def now_text() -> str:
    return now_beijing().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return now_beijing().strftime("%H:%M:%S")


def log(message: str) -> None:
    print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def parse_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip() or str(default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum)) from exc
    if value < minimum or value > maximum:
        raise ValueError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum))
    return value


def redact(text: Any, limit: int = 200) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    for secret in sorted({item for item in SECRETS if item}, key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(
        r"(?i)(cookie|token|stoken|ltoken|authorization|session|signature|"
        r"device[_-]?id|cookie_token(?:_v2)?)\s*[:=]\s*[^\s,;]+",
        "[敏感字段已隐藏]",
        value,
    )
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return value[:limit] if value else "未提供业务消息"


def remember_secret(value: str) -> None:
    text = (value or "").strip()
    if text and text not in SECRETS:
        SECRETS.append(text)


def random_string(n: int) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


def set_device(device_id: Optional[str]) -> None:
    global _DEVICE
    _DEVICE = (device_id or "").strip() or None


def gen_ds() -> str:
    t = str(int(time.time()))
    r = random_string(6)
    c = hashlib.md5("salt={}&t={}&r={}".format(DS_SALT_WEB, t, r).encode()).hexdigest()
    return "{},{},{}".format(t, r, c)


def parse_cookie(cookie_str: str) -> Dict[str, str]:
    cookies: Dict[str, str] = {}
    for item in cookie_str.replace("\n", "").split(";"):
        item = item.strip()
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key:
            cookies[key] = value
            if value and key.lower() in {
                "stoken",
                "ltoken",
                "ltoken_v2",
                "cookie_token",
                "cookie_token_v2",
                "device_id",
                "devicefp",
            }:
                remember_secret(value)
    return cookies


def validate_cookie_fields(cookies: Dict[str, str]) -> str:
    """返回将使用的凭证形态说明；字段不足时抛错。"""
    if cookies.get("account_id") and cookies.get("cookie_token"):
        return "v1(cookie_token)"
    if cookies.get("account_id") and cookies.get("cookie_token_v2"):
        return "v2(cookie_token_v2)"
    if cookies.get("stoken"):
        return "stoken"
    raise ValueError("Cookie 缺少有效字段(account_id+cookie_token[_v2] 或 stoken)")


def load_accounts() -> List[str]:
    raw = os.getenv("MIYOUSHE_COOKIE", "")
    accounts = [line.strip() for line in raw.splitlines() if line.strip() and not line.strip().startswith("#")]
    if not accounts:
        raise ValueError(
            "未配置 MIYOUSHE_COOKIE；请每行填写一个账号 Cookie"
            "（可用本地扫码工具获取，详见参数说明）"
        )
    for cookie in accounts:
        remember_secret(cookie)
        cookies = parse_cookie(cookie)
        validate_cookie_fields(cookies)
    return accounts


def passport_headers(device_id: Optional[str] = None) -> Dict[str, str]:
    return {
        "User-Agent": "HYPContainer/1.3.3.182",
        "x-rpc-app_id": "ddxf5dufpuyo",
        "x-rpc-client_type": "3",
        "x-rpc-device_id": device_id or _DEVICE or random_string(16),
        "Accept": "application/json, text/plain, */*",
    }


def web_headers(cookie_str: str) -> Dict[str, str]:
    return {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 12; Unspecified Device) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Version/4.0 Chrome/103.0.5060.129 Mobile "
            "Safari/537.36 miHoYoBBS/2.109.0"
        ),
        "x-rpc-app_version": "2.109.0",
        "x-rpc-client_type": "5",
        "Origin": "https://act.mihoyo.com",
        "Referer": "https://act.mihoyo.com/",
        "x-rpc-channel": "miyousheluodi",
        "X-Requested-With": "com.mihoyo.hyperion",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,en-US;q=0.8",
        "Connection": "keep-alive",
        "x-rpc-device_id": _DEVICE or random_string(32),
        "Cookie": cookie_str,
    }


class ServiceStop(RuntimeError):
    pass


class ExpiredAccount(ServiceStop):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_app(salt, body='', query=''):
    stamp = str(int(time.time()))
    nonce = str(100000 + secrets.randbelow(100001))
    material = f'salt={salt}&t={stamp}&r={nonce}&b={body}&q={query}'
    return f'{stamp},{nonce},{hashlib.md5(material.encode()).hexdigest()}'


def http_json(method, url, headers, timeout, params=None, body=None):
    if params:
        url += ('&' if '?' in url else '?') + urllib.parse.urlencode(params)
    data = json.dumps(body,ensure_ascii=False,separators=(',',':')).encode() if body is not None else None
    headers = dict(headers)
    if data is not None:
        headers.setdefault('Content-Type','application/json; charset=utf-8')
    req = urllib.request.Request(url,data=data,headers=headers,method=method.upper())
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES+1)
    except urllib.error.HTTPError as error:
        with error:
            if error.code in (301,302,303,307,308,401,403,412,429):
                raise ServiceStop(f'服务要求重新登录、验证或降低频率（HTTP {error.code}）') from None
            raise RuntimeError(f'官方服务返回 HTTP {error.code}') from None
    except (urllib.error.URLError,TimeoutError):
        raise RuntimeError('网络请求失败或超时，保留待核验记录') from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError('接口响应超过安全上限')
    try:
        payload = json.loads(raw)
    except (ValueError,RecursionError):
        raise RuntimeError('接口未返回有效 JSON') from None
    if not isinstance(payload,dict) or type(payload.get('retcode')) not in (int,str):
        raise RuntimeError('官方业务码缺失')
    try:
        code = int(payload['retcode'])
    except (ValueError,OverflowError):
        raise RuntimeError('官方业务码无效') from None
    payload['retcode'] = code
    body_path = urllib.parse.urlsplit(url).path
    reason = payload.get('message')
    status = payload.get('data')
    if code in (1034,429,403) or (isinstance(reason,str) and re.search(
            r'验证码|风控|访问受限|操作频繁|安全验证|captcha|risk control',reason,re.I)) or (
            isinstance(status,dict) and (status.get('need_captcha') is True or status.get('is_risk') is True or bool(status.get('gt'))
                or bool(status.get('challenge')) or status.get('risk_code',0) not in (0,'0',None))):
        raise ServiceStop('官方要求人工验证或降低频率，当前账号停止')
    if code in LOGIN_INVALID and not (code == 1008 and body_path == '/apihub/app/api/signIn'):
        raise ExpiredAccount('官方会话已失效，请使用本人登录更新')
    return payload


def refresh_cookie_token(cookies, timeout, *, legacy=False):
    secret = cookies.get('stoken','')
    uid = cookies.get('stuid') or cookies.get('ltuid') or cookies.get('account_id')
    mid = cookies.get('mid','')
    if not secret or not uid or (secret.startswith('v2_') and not mid):
        raise RuntimeError('本人续期凭据或账号字段不足')
    header = f'stoken={secret};stuid={uid}' + (f';mid={mid}' if mid else '')
    remember_secret(header)
    headers = {**passport_headers(_DEVICE),'Cookie':header}
    if legacy:
        if not _DEVICE:
            raise RuntimeError('旧组合续期需要本人登录设备标识')
        params = {'stoken':secret}
        # Keep verified DS protocol constants with their corresponding public service URL.
        headers['DS'] = signed_app('xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs',query=urllib.parse.urlencode(params))
        headers.update({'x-rpc-client_type':'2','x-rpc-app_version':'2.109.0','x-requested-with':'com.mihoyo.hyperion'})
        if cookies.get('devicefp'):
            headers['x-rpc-device_fp'] = cookies['devicefp']
    else:
        params = {'stoken':secret,'uid':uid,'mid':mid}
    reply = http_json('GET',PASSPORT_API+'/account/auth/api/getCookieAccountInfoBySToken',headers,timeout,params=params)
    if legacy and reply.get('retcode') in (-404,404):
        reply = http_json('GET',TAKUMI_API+'/auth/api/getCookieAccountInfoBySToken',
                          {'Accept':'application/json','Cookie':header},timeout)
    result = reply.get('data') if reply.get('retcode') == 0 else None
    token = result.get('cookie_token') if isinstance(result,dict) else None
    if not isinstance(token,str) or not token or not token.isascii() or re.search(r'[;\x00-\x1f\x7f]',token):
        raise RuntimeError('官方没有返回可确认的新 cookie_token')
    remember_secret(token)
    return f'account_id={uid};cookie_token={token}'




def build_web_cookie(cookies: Dict[str, str], timeout: float) -> str:
    if cookies.get("account_id") and cookies.get("cookie_token"):
        built = "account_id={};cookie_token={}".format(
            cookies["account_id"], cookies["cookie_token"]
        )
        remember_secret(built)
        return built
    if cookies.get("account_id") and cookies.get("cookie_token_v2"):
        keys = [
            "account_id",
            "account_mid_v2",
            "cookie_token_v2",
            "ltoken_v2",
            "ltmid_v2",
            "mid",
            "devicefp",
        ]
        parts = ["{}={}".format(k, cookies[k]) for k in keys if cookies.get(k)]
        built = ";".join(parts)
        remember_secret(built)
        return built
    if cookies.get("stoken"):
        return refresh_cookie_token(cookies, timeout)
    raise RuntimeError("Cookie 缺少有效字段(account_id+cookie_token[_v2] 或 stoken)")




def luna_request(
    method: str,
    path: str,
    game: Dict[str, str],
    cookie_str: str,
    timeout: float,
    **params: Any,
) -> Dict[str, Any]:
    base = '/event/bbs_sign_reward' if game.get('legacy_role') else '/event/luna'+game['sub']
    url = f"{game['base']}{base}/{path}"
    headers = web_headers(cookie_str)
    if game["signgame"]:
        headers["x-rpc-signgame"] = game["signgame"]
    if game.get('legacy_role'):
        salt = 'h8w582wxwgqvahcdkpvdhbh2w9casgfl'
        stamp = str(int(time.time()))
        nonce = ''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(6))
        headers['DS'] = f'{stamp},{nonce},'+hashlib.md5(f'salt={salt}&t={stamp}&r={nonce}'.encode()).hexdigest()
        headers['x-rpc-app_version'] = '2.3.0'
    else:
        headers['DS'] = gen_ds()
    payload = {"lang": "zh-cn", "act_id": game["act_id"]}
    payload.update(params)
    if method.lower() == "get":
        return http_json("GET", url, headers, timeout, params=payload)
    return http_json("POST", url, headers, timeout, body=payload)


def get_awards(game: Dict[str, str], cookie_str: str, timeout: float) -> List[Dict[str, Any]]:
    try:
        data = luna_request("get", "home", game, cookie_str, timeout)
    except ServiceStop:
        raise
    except (OSError,RuntimeError):
        return []
    if data.get("retcode") != 0:
        return []
    awards = ((data.get("data") or {}) if isinstance(data.get("data"), dict) else {}).get("awards")
    return awards if isinstance(awards, list) else []


def award_of(awards: List[Dict[str, Any]], day_1based: int) -> str:
    if awards and 1 <= day_1based <= len(awards):
        item = awards[day_1based - 1]
        if isinstance(item, dict) and item.get("name"):
            return "「{}」x{}".format(item.get("name"), item.get("cnt", 1))
    return ""


def boolish(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return bool(value)


def sign_game(game, role, cookie, timeout):
    uid,region = str(role['game_uid']),role['region']
    params = {'uid':uid,'region':region}
    status = luna_request('get','info',game,cookie,timeout,**params)
    state = status.get('data') if status.get('retcode') == 0 else None
    if not isinstance(state,dict) or state.get('is_sign') not in (True,False,1,0,'1','0','true','false'):
        raise RuntimeError('官方未返回明确的角色签到状态')
    if boolish(state.get('first_bind')):
        raise ServiceStop('首次绑定，请先在米游社官方客户端完成签到')
    days = state.get('total_sign_day')
    if isinstance(days,str) and days.isdigit():
        days = int(days)
    if type(days) is not int or not 0 <= days <= 32:
        raise RuntimeError('官方签到天数字段无效')
    if boolish(state['is_sign']):
        award = award_of(get_awards(game,cookie,timeout),days)
        return 'alreadyComplete', f'本月已签到 {days} 天' + (f' · {award}' if award else '')
    result = luna_request('post','sign',game,cookie,timeout,**params)
    if result.get('retcode') not in (0,ALREADY_SIGNED):
        raise RuntimeError('官方签到写入回执未确认')
    after = luna_request('get','info',game,cookie,timeout,**params)
    proof = after.get('data') if after.get('retcode') == 0 else None
    if not isinstance(proof,dict) or not boolish(proof.get('is_sign')):
        raise RuntimeError('写入后官方回读未确认已签到')
    data = result.get('data')
    award = data.get('award') if isinstance(data,dict) else None
    if isinstance(award,dict) and award.get('name'):
        award_text = f"{redact(award['name'],48)} × {redact(award.get('cnt',1),12)}"
    else:
        award_text = award_of(get_awards(game,cookie,timeout),min(32,days+1))
    return ('alreadyComplete' if result['retcode']==ALREADY_SIGNED else 'success'), (
        '官网回读已确认今天签到' + (f' · {redact(award_text,72)}' if award_text else ''))




def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID,
        Path(__file__).name,
        SCRIPT_FILENAME,
        "candidate.py",
        "scripts/miyoushe_sign.py",
        "miyoushe", "b59e31965541a4fa", "task_b59e3196.py", "scripts/task_b59e3196.py",
        "0c4949f3b1b01793", "task_0c4949f3.py", "scripts/task_0c4949f3.py",
        script_path,
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled(no_notify: bool = False) -> bool:
    if no_notify:
        return False
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value not in TRUE_VALUES and value != "auto":
        log("{} QINGLONG_NOTIFY 值无效，按 auto 处理".format(ICONS["warning"]))
    return notification_selected()


def python_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    paths.append(Path(__file__).resolve().parent / "notify.py")
    return paths


def js_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "sendNotify.js")
    paths.extend(
        [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
    )
    return paths


def send_notification(title: str, body: str, dry_run: bool, no_notify: bool = False) -> str:
    if not notification_enabled(no_notify=no_notify):
        log("通知状态：已按 QINGLONG_NOTIFY、脚本选择规则或 --no-notify 关闭")
        return "disabled"
    if dry_run:
        log("通知状态：断网预演中仅生成脱敏通知摘要，不调用通知网络")
        return "dry-run"

    python_runner = (
        "import importlib,importlib.util,json,sys;"
        "sys.path.insert(0,sys.argv[2]);"
        "p=sys.argv[1];"
        "s=importlib.util.spec_from_file_location('qinglong_notify',p) if p else None;"
        "m=importlib.util.module_from_spec(s) if s else importlib.import_module('notify');"
        "s.loader.exec_module(m) if s else None;"
        "a=json.load(sys.stdin);m.send(a['title'],a['body'])"
    )
    paths = [None] + [path for path in python_notifier_paths() if path.is_file()]
    for path in paths:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    python_runner,
                    str(path) if path else "",
                    str(Path(__file__).resolve().parent),
                ],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                log("通知状态：{} 已调用".format("notify.py" if path else "notify.send"))
                return "sent"
        except Exception:
            continue

    node = shutil.which("node")
    if node:
        js_runner = (
            "const n=require(process.argv[1]);"
            "Promise.resolve(n.sendNotify(process.argv[2],process.argv[3]))"
            ".then(()=>process.exit(0)).catch(()=>process.exit(1));"
        )
        for path in js_notifier_paths():
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_runner, str(path), title, body],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知状态：sendNotify.js 已调用")
                    return "sent"
            except Exception:
                continue

    log("{} 通知状态：未找到可用通知器或通知发送失败，不改变业务退出码".format(ICONS["warning"]))
    return "unavailable"


def print_summary(summary: Dict[str, Any]) -> None:
    print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


@dataclass
class AccountPlan:
    cookie: str = field(repr=False)
    mode: str = 'native'
    legacy: dict = field(default_factory=dict,repr=False)
    role: tuple[str,str] | None = None


GAME_KEYS = {'genshin':'hk4e_cn','honkaisr':'hkrpg_cn','zzz':'nap_cn','honkai3rd':'bh3_cn'}
PARTITIONS = {'1':'崩坏3','2':'原神','3':'崩坏2','4':'未定事件簿','5':'大别野','6':'崩坏：星穹铁道',
              '8':'绝区零','9':'崩坏：因缘精灵','10':'星布谷地'}
ROLE_ACTIVITY = 'e202009291139501'


def account_plan(mode):
    if mode == 'role':
        for line in (os.getenv('MIYOUSHE_ROLE_ACCOUNTS') or os.getenv('MYS_ACCOUNTS','')).splitlines():
            if not line.strip():
                continue
            first,separator,cookie = line.strip().partition('|')
            uid,_,region = first.partition(',')
            region = region.strip() or 'cn_gf01'
            if not separator or not re.fullmatch(r'\d{6,12}',uid.strip()) or not re.fullmatch(r'cn_[a-z0-9]+',region):
                raise ValueError('MYS_ACCOUNTS 须使用 UID,区服|完整 Cookie')
            cookie = cookie.strip()
            if not cookie or not cookie.isascii() or re.search(r'[\x00-\x1f\x7f]',cookie) or not parse_cookie(cookie):
                raise ValueError('旧原神账号的 Cookie 格式无效')
            yield AccountPlan(cookie,mode,role=(uid.strip(),region))
        return
    if mode == 'legacy-combo':
        for line in os.getenv('QL_CHECKIN_ACCOUNTS','').splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError,RecursionError):
                raise ValueError('旧组合账号须为逐行 JSON') from None
            prefs = row.get('mihoyo') if isinstance(row,dict) else None
            if prefs is None:
                continue
            if not isinstance(prefs,dict) or type(prefs.get('enabled',True)) is not bool:
                raise ValueError('旧组合的米游社对象或启用开关无效')
            if not prefs.get('enabled',True):
                continue
            keys = ('stoken','stuid','device_id','mid','cookie_token','account_id','devicefp')
            values = {key:prefs.get(key,'') for key in keys}
            if not all(isinstance(value,str) and value.isascii() and not re.search(r'[;\x00-\x1f\x7f]',value) for value in values.values()):
                raise ValueError('旧组合凭据字段格式无效')
            if not values['stoken'] or not re.fullmatch(r'\d{3,24}',values['stuid']) or not values['device_id']:
                raise ValueError('旧组合的米游社账号缺少 stoken、stuid 或本人 device_id')
            if values['stoken'].startswith('v2_') and not values['mid']:
                raise ValueError('v2 stoken 需要同账号 mid')
            partitions = prefs.get('bbs_gids',['2','6','8'])
            games = prefs.get('game_sign',['genshin','honkaisr','zzz'])
            community = prefs.get('bbs_checkin',True)
            if type(community) is not bool or not isinstance(partitions,list) or not isinstance(games,list) or any(
                not isinstance(item,str) or item not in PARTITIONS for item in partitions
            ) or any(not isinstance(item,str) or item not in GAME_KEYS for item in games):
                raise ValueError('米游社米游币分区、游戏列表或开关有误')
            entries = {key:value.strip() for key,value in values.items() if value}
            entries['account_id'] = entries.get('account_id') or entries['stuid']
            yield AccountPlan(';'.join(f'{key}={value}' for key,value in entries.items()),mode,
                              {'bbs':community,'partitions':tuple(dict.fromkeys(partitions)),
                               'games':tuple(GAME_KEYS[key] for key in dict.fromkeys(games))})
        return
    for cookie in load_accounts():
        yield AccountPlan(cookie)


def own_partitions(account):
    if account.mode == 'legacy-combo':
        return account.legacy['partitions'] if account.legacy['bbs'] else ()
    if account.mode != 'native' or not truthy('MIYOUSHE_COMMUNITY'):
        return ()
    raw = os.getenv('MIYOUSHE_BBS_GIDS','2,6,8').split(',')
    if any(item.strip() not in PARTITIONS for item in raw):
        raise ValueError('MIYOUSHE_BBS_GIDS 包含无效分区')
    return tuple(dict.fromkeys(item.strip() for item in raw))


def pick_roles(cookie, games, timeout):
    output = []
    for game in games:
        reply = http_json('GET',BINDING_URL,web_headers(cookie),timeout,params={'game_biz':game['biz']})
        data = reply.get('data') if reply.get('retcode') == 0 else None
        rows = data.get('list') if isinstance(data,dict) else None
        if not isinstance(rows,list):
            raise RuntimeError(f"{game['name']}角色列表未确认")
        for role in rows:
            if not isinstance(role,dict):
                continue
            uid,region = str(role.get('game_uid','')),str(role.get('region',''))
            if not re.fullmatch(r'\d{4,24}',uid) or not re.fullmatch(r'[a-z0-9_]{2,32}',region):
                raise RuntimeError('官方角色字段不完整')
            output.append((game,role))
    return output


def prepare_web(account, cookies, games, timeout, verify_only):
    if account.mode == 'role':
        return account.cookie,pick_roles(account.cookie,games,timeout)
    existing = bool(cookies.get('cookie_token') or cookies.get('cookie_token_v2')) and bool(cookies.get('account_id'))
    can_refresh = not verify_only and (account.mode != 'legacy-combo' or truthy('QL_CHECKIN_REFRESH_AUTH'))
    if existing:
        web = build_web_cookie(cookies,timeout)
        try:
            return web,pick_roles(web,games,timeout)
        except ExpiredAccount:
            if not can_refresh or not cookies.get('stoken'):
                raise
    elif not can_refresh:
        raise RuntimeError('需要同账号有效网页凭据；未启用会话续期')
    web = refresh_cookie_token(cookies,timeout,legacy=account.mode == 'legacy-combo')
    return web,pick_roles(web,games,timeout)


def board_headers(cookies, body):
    stoken, uid, device = cookies.get('stoken'),cookies.get('stuid'),_DEVICE
    if not stoken or not re.fullmatch(r'\d{3,24}',uid or '') or not device:
        raise RuntimeError('米游币打卡需要本人 stoken、stuid 与设备 ID')
    if stoken.startswith('v2_') and not cookies.get('mid'):
        raise RuntimeError('v2 stoken 缺少 mid')
    credential = 'stoken={};stuid={}'.format(stoken,uid)
    if cookies.get('mid'):
        credential += ';mid='+cookies['mid']
    return {'Cookie':credential,'Accept':'application/json','Content-Type':'application/json; charset=utf-8',
            'User-Agent':'miHoYoBBS/2.109.0','x-rpc-client_type':'2','x-rpc-app_version':'2.109.0',
            'x-rpc-app_id':'bll8iq97cem8','x-rpc-device_id':device,
            'DS':signed_app('t0qEgfub6cvueAPgR5m9aQWWVciEer7v',body)}


def board_status(cookies, timeout):
    session = 'account_id={};cookie_token={}'.format(cookies['account_id'],cookies['cookie_token']) if (
        cookies.get('account_id') and cookies.get('cookie_token')) else board_headers(cookies,'')['Cookie']
    try:
        reply = http_json('GET','https://bbs-api.miyoushe.com/apihub/wapi/getUserMissionsState',
                         {'Cookie':session,'User-Agent':'miHoYoBBS/2.109.0','Referer':'https://webstatic.mihoyo.com/'},
                         timeout,params={'point_sn':'myb'})
    except ExpiredAccount:
        return 'unknown','米游币状态未获读取，打卡按本人 App 会话验证'
    data = reply.get('data') if reply.get('retcode') == 0 else None
    if not isinstance(data,dict) or type(data.get('can_get_points')) is not int:
        return 'unknown','米游币状态接口未返回明确计数'
    gained,total = data.get('already_received_points'),data.get('total_points')
    detail = f'当前 {gained} / {total} 米游币' if type(gained) is int and type(total) is int else '官方积分状态已读取'
    return ('full' if data['can_get_points']==0 else 'available'), detail


def board_sign(cookies, gid, timeout):
    fields = {'gids':gid}
    body = json.dumps(fields,separators=(',',':'),ensure_ascii=False)
    reply = http_json('POST','https://bbs-api.miyoushe.com/apihub/app/api/signIn',board_headers(cookies,body),timeout,body=fields)
    code = reply.get('retcode')
    if code == 0:
        return 'success','官方确认分区打卡已完成'
    if code in (1008,-5003) or reply.get('message') in ('今日已打卡','今日已签到'):
        return 'alreadyComplete','官方确认该分区今日已打卡'
    raise RuntimeError('分区打卡回执未确认')


def day_action(action, work):
    base = Path(os.getenv('MIYOUSHE_STATE_DIR') or str(Path(os.getenv('QL_DIR','/ql/data'))/'config'/'miyoushe-state'))
    if not base.is_absolute():
        raise RuntimeError('MIYOUSHE_STATE_DIR 须为绝对路径')
    mission = hashlib.sha256(json.dumps(action,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    day = base/now_beijing().date().isoformat()
    try:
        day.mkdir(parents=True,exist_ok=True,mode=0o700)
        file = day/mission
        handle = os.open(file,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        marker = file.read_text(encoding='ascii')
        if marker == 'confirmed\n':
            return 'alreadyComplete','同一角色或分区已确认完成'
        return 'skipped','同一动作已有待核验记录，停止重复提交'
    with os.fdopen(handle,'w',encoding='ascii') as stream:
        stream.write('pending\n')
        stream.flush()
        os.fsync(stream.fileno())
        outcome,detail = work()
        if outcome in {'success','alreadyComplete'}:
            stream.seek(0)
            stream.write('confirmed\n')
            stream.truncate()
            stream.flush()
            os.fsync(stream.fileno())
        return outcome,detail


def account_run(account, index, total, dry, options, seen_scopes):
    began = time.monotonic()
    stages = []
    blocked = False
    errors = []
    state = {'success':'✅','alreadyComplete':'☑️','skipped':'⏭️','failed':'❌'}
    cookies = parse_cookie(account.cookie)
    configured_device = cookies.get('device_id') or os.getenv('MIYOUSHE_DEVICE_ID') or os.getenv('DEVICE_ID')
    set_device(configured_device)
    remember_secret(account.cookie)
    if configured_device:
        remember_secret(configured_device)

    def stage(name, action=None, *, preview=False, reason='未启用或前置步骤未确认'):
        nonlocal blocked
        t0 = time.monotonic()
        log(f'🔄 账号 {index} · 阶段 {len(stages)+1} · {name}')
        outcome, detail, data = 'skipped', reason, None
        if blocked:
            detail = '服务验证或限流后停止当前账号'
        elif action is not None:
            if dry and not preview:
                detail = '断网预演，未发出请求或写入'
            else:
                try:
                    outcome,detail,data = action()
                except (OSError,ValueError,RuntimeError) as error:
                    blocked = isinstance(error,ServiceStop)
                    outcome,detail = 'failed',redact(error,80)
                    errors.append(detail)
        elapsed = round(time.monotonic()-t0,3)
        stages.append({'name':name,'outcome':outcome,'detail':detail,'elapsedSeconds':elapsed})
        log(f'{state[outcome]} 账号 {index} · {name} · {detail} · 耗时 {elapsed:.3f} 秒')
        return data

    scope_games = (set(account.legacy.get('games',[])) if account.mode == 'legacy-combo' else
                   {'hk4e_cn'} if account.mode == 'role' else options['games'] or {game['biz'] for game in GAMES if game['biz'] != 'bh3_cn'})
    games = [game for game in GAMES if game['biz'] in scope_games]
    if account.mode == 'role':
        games = [{**game,'act_id':options['role_activity'],'legacy_role':True} for game in games]
    partitions = own_partitions(account)
    scope = (account.mode,tuple(sorted(scope_games)),tuple(sorted(partitions)),account.role)
    fingerprint = hashlib.sha256(account.cookie.encode()).digest()

    def validate_config():
        if (fingerprint,scope) in seen_scopes:
            return 'skipped','同一凭据已列出相同任务范围',False
        seen_scopes.add((fingerprint,scope))
        if account.mode != 'role':
            validate_cookie_fields(cookies)
        if partitions:
            board_headers(cookies,'')
        return 'success','配置验证通过，凭据已隐藏',True

    log(f'════ 账号 {index}/{total} 开始 · {account.mode} · 凭据与完整标识已隐藏 ════')
    valid = stage('核验本人凭据与任务范围',validate_config,preview=True)
    identity = cookies.get('stuid') or cookies.get('account_id') or ''
    timeout = options['timeout']
    verify_only = options['verify_only']

    def simple(operation):
        outcome,detail = operation()
        return outcome,detail,None

    def inspect_points():
        result,detail = board_status(cookies,timeout)
        return ('skipped' if result=='unknown' else 'success'),detail,result

    current_points = stage('读取米游币任务状态',inspect_points if valid and partitions else None)
    for gid in partitions:
        enabled = valid and current_points != 'full' and not verify_only
        reason = '官方显示今日积分已拿满' if current_points == 'full' else '只读核验或配置核验未通过'
        stage(f'{PARTITIONS[gid]}分区打卡',
              (lambda gid=gid: simple(lambda: day_action(('community',identity,gid),lambda: board_sign(cookies,gid,timeout))))
              if enabled else None,reason=reason)

    def official_roles():
        web,roles = prepare_web(account,cookies,games,timeout,verify_only)
        if account.role:
            roles = [(game,role) for game,role in roles if (str(role.get('game_uid')),role.get('region')) == account.role]
            if not roles:
                raise RuntimeError('网页登录用户未绑定所填原神角色')
        masked = ', '.join(str(role['game_uid'])[-4:] for _,role in roles[:3])
        detail = f'已验证 {len(roles)} 个绑定角色' + (f'，编号尾号 {masked}' if masked else '')
        return 'success',detail,(web,roles)

    binding = stage('验证网页登录与绑定角色',official_roles if valid and games else None)
    if dry:
        for game in games:
            stage(f"{game['name']}角色签到及奖励", (lambda: None) if valid and not verify_only else None)
    elif binding:
        web,roles = binding
        unique_roles = {(game['act_id'],str(role['game_uid']),role['region']):(game,role) for game,role in roles}
        for position,((activity,uid,region),(game,role)) in enumerate(unique_roles.items(),1):
            if position > 1 and options['game_gap'] and not blocked and not verify_only:
                time.sleep(options['game_gap'])
            state_action = ('game', 'role-event' if game.get('legacy_role') else 'luna',activity,uid,region)
            name = f"{game['name']}签到及奖励 · 角色尾号 {uid[-4:]}"
            stage(name,(lambda game=game,role=role,key=state_action:
                simple(lambda: day_action(key,lambda: sign_game(game,role,web,timeout)))) if not verify_only else None,
                reason='只核验官方身份，不续期或写入签到')
        if not roles:
            stage('游戏签到跳过',reason='选择范围内没有绑定角色')
    results = {key:sum(entry['outcome']==key for entry in stages) for key in state}
    elapsed = round(time.monotonic()-began,3)
    action_results = [row for row in stages if (row['name'].endswith('分区打卡') or '签到及奖励' in row['name'])]
    status = ('failed' if results['failed'] else 'skipped' if dry or valid is not True else 'success' if
              any(row['outcome']=='success' for row in action_results) else 'alreadyComplete' if
              any(row['outcome']=='alreadyComplete' for row in action_results) else 'skipped')
    log(f"{state[status]} 账号 {index} 结束 · 总任务 {len(stages)} · 成功 {results['success']} · 已完成 {results['alreadyComplete']} · "
        f"跳过 {results['skipped']} · 失败 {results['failed']} · 耗时 {elapsed:.3f} 秒")
    log(f'📊 账号进度 {index}/{total} ({100*index/total:.1f}%)')
    return {'index':index,'outcome':status,'elapsedSeconds':elapsed,'stages':stages,'errors':errors,
            'stats':{'total':len(stages),**results}}


def main(argv=None):
    started = time.monotonic()
    start_time = now_text()
    parser = argparse.ArgumentParser(description=TASK_NAME)
    parser.add_argument('--mode',choices=['native','role','legacy-combo'],default='native')
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--verify-only',action='store_true')
    parser.add_argument('--no-notify',action='store_true')
    args = parser.parse_args(argv)
    dry = args.dry_run or truthy('MIYOUSHE_DRY_RUN') or (args.mode=='role' and truthy('MYS_DRY_RUN')) or (
        args.mode=='legacy-combo' and truthy('QL_CHECKIN_DRY_RUN'))
    print(f'🎮 {TASK_NAME} · 开始时间 {start_time} · 运行模式 {"断网预演" if dry else args.mode}')
    rows,problem = [],None
    total = 0
    try:
        options = {'timeout':parse_int_env('MIYOUSHE_TIMEOUT',DEFAULT_TIMEOUT,3,120),
                   'game_gap':parse_int_env('MIYOUSHE_GAME_GAP',3,0,30),
                   'games':set(filter(None,(value.strip() for value in os.getenv('MIYOUSHE_ONLY','').split(',')))),
                   'verify_only':args.verify_only,'role_activity':os.getenv('MYS_ACT_ID',ROLE_ACTIVITY).strip()}
        if options['games'] - set(GAME_KEYS.values()):
            raise ValueError('MIYOUSHE_ONLY 包含无效游戏')
        if args.mode == 'role' and not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',options['role_activity']):
            raise ValueError('MYS_ACT_ID 须是官方活动编号')
        accounts = list(account_plan(args.mode))
        total = len(accounts)
        log(f'📋 账号数量 {total}')
        if not total:
            raise ValueError('当前模式未配置可用账号')
        seen = set()
        gap = parse_int_env('MIYOUSHE_ACCOUNT_GAP',2,0,60)
        for index, account in enumerate(accounts,1):
            rows.append(account_run(account,index,total,dry,options,seen))
            if index < total and not dry and gap:
                time.sleep(gap)
    except (ValueError,RuntimeError) as error:
        problem = redact(error)
        log(f'❌ 配置核验失败 · {problem}')
    outcomes = ('success','alreadyComplete','skipped','failed')
    account_totals = {key:sum(row['outcome']==key for row in rows) for key in outcomes}
    task_totals = {key:sum(row['stats'][key] for row in rows) for key in outcomes}
    failures = account_totals['failed']
    exit_code = 2 if problem else int(failures>0)
    status = ('configuration-error' if problem else 'partial-failure' if failures and (account_totals['success'] or account_totals['alreadyComplete'])
              else 'failure' if failures else 'dry-run' if dry else 'success')
    lines = [f'🎮 {TASK_NAME} · {status}',f'📊 账号总数 {total} · 成功 {account_totals["success"]} · 已完成 {account_totals["alreadyComplete"]} · '
             f'跳过 {account_totals["skipped"]} · 失败 {failures}',f'📊 子任务总数 {sum(task_totals.values())} · 成功 {task_totals["success"]} · '
             f'已完成 {task_totals["alreadyComplete"]} · 跳过 {task_totals["skipped"]} · 失败 {task_totals["failed"]}']
    for row in rows:
        for step in row['stages']:
            lines.append(f'账号 {row["index"]} · {step["name"]} · {step["detail"]} · 耗时 {step["elapsedSeconds"]:.3f} 秒')
    if problem:
        lines.append(problem)
    footer,_ = random_text(dry_run=dry or bool(problem),timeout=3)
    notification = send_notification(TASK_NAME,'\n'.join([*lines,footer]),dry or bool(problem),no_notify=args.no_notify)
    finished = now_text()
    elapsed = round(time.monotonic()-started,3)
    for line in lines[:3]:
        log(line)
    log(f'🏁 完成时间 {finished} · 最终状态 {status} · 耗时 {elapsed:.3f} 秒 · 通知 {notification}')
    if dry and exit_code == 0:
        print('DRY_RUN_OK: no network requests or file writes')
    print_summary({'status':status,'mode':'dry-run' if dry else args.mode,'accounts':dict(total=total,**account_totals),
                   'tasks':dict(total=sum(task_totals.values()),**task_totals),'accountResults':rows,'notification':notification,
                   'elapsedSeconds':elapsed,'startedAt':start_time,'finishedAt':finished,'exitCode':exit_code})
    print(footer,flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
