#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 米哈游国服游戏签到
# cron: 6 8 * * *
#
# 来源：nekwken/MihoyoBBSAutoSigner engine/MihoyoBBSTools/gamecheckin.py（MIT）
# 参考同仓 account.py / captcha.py / config.py（角色列表、可选打码、默认开关）
# 未合并 cloudgames.py：云游戏使用 combo_token，与网页 Cookie 游戏签到凭据不同，宜独立调度。
#
# MIT License
#
# Copyright (c) 2026 nekwken / MihoyoBBSAutoSigner contributors
# Copyright (c) Womsxd and MihoyoBBSTools contributors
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
#
# qinglong-notification-tasks: 校验账号配置,崩坏学园2,崩坏3,未定事件簿,原神,崩坏：星穹铁道,绝区零
"""米哈游国服游戏签到（青龙独立维护版）。

功能清点（相对上游 gamecheckin.py）：
- 查询米游社绑定角色并为已绑定角色执行国服月卡签到
- 支持崩坏学园2 / 崩坏3 / 未定事件簿 / 原神 / 崩坏：星穹铁道 / 绝区零
- 默认仅开启原神（与上游 config 默认一致）；可通过 MIHOYOBBS_GAMES 显式选择
- Cookie / stoken 可刷新 cookie_token；可选打码平台协助过验证码
- 展示角色昵称等公开身份；已签到视为业务成功的「已完成」

未合并：
- cloudgames.py（云原神/云星铁/云绝区零，combo_token 与调度独立）
- 托盘人工验证码与写配置文件副作用（清 Cookie、关闭游戏开关等已移除）

环境变量：
  MIHOYOBBS_COOKIE        必填。每行一个账号完整 Cookie（可含 cookie_token/stoken/stuid/mid）
  MIHOYOBBS_GAMES         可选。游戏开关，默认 genshin；all 或逗号分隔代号
  MIHOYOBBS_BLACKLIST     可选。跳过的游戏 UID，逗号分隔
  MIHOYOBBS_DEVICE_ID     可选。请求设备 ID；Cookie 内 device_id 优先
  MIHOYOBBS_TIMEOUT       可选。单次 HTTP 超时秒，默认 15
  MIHOYOBBS_RETRIES       可选。验证码触发时的重试次数，默认 3
  MIHOYOBBS_CAPTCHA_TYPE  可选。rrocr / yescaptcha
  MIHOYOBBS_CAPTCHA_KEY   可选。打码平台密钥
  MIHOYOBBS_CAPTCHA_API   可选。打码接口地址
  MIHOYOBBS_DRY_RUN       1/true/yes/on 完全断网预演
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR 见通知策略
"""

from __future__ import annotations

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import fnmatch
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import random
import re
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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

TITLE = "米哈游国服游戏签到"
CATALOG_ID = "dbde2f1e4b7395ba"
SCRIPT_FILENAME = "mihoyobbs_gamecheckin.py"
CONFIG_TASK = "校验账号配置"
NOTIFICATION_TASKS = [
    CONFIG_TASK,
    "崩坏学园2",
    "崩坏3",
    "未定事件簿",
    "原神",
    "崩坏：星穹铁道",
    "绝区零",
]

WEB_API = "https://api-takumi.mihoyo.com"
NAP_API = "https://act-nap-api.mihoyo.com"
PASSPORT_API = "https://passport-api.mihoyo.com"
BINDING_COOKIE_URL = WEB_API + "/binding/api/getUserGameRolesByCookie"
BINDING_STOKEN_URL = WEB_API + "/binding/api/getUserGameRolesByStoken"
COOKIE_BY_STOKEN_URL = WEB_API + "/auth/api/getCookieAccountInfoBySToken"

MIHOYOBBS_VERSION = "2.114.0"
SALT_WEB = "d9200c846b10886e8c874fc33c8f308b"
SALT_APP = "47f15f1b66bee46b816115d8e8e6ebb6"
VERIFY_KEY = "bll8iq97cem8"
LANG = "zh-cn"
MAX_RESPONSE_BYTES = 512 * 1024
DEFAULT_TIMEOUT = 15
DEFAULT_RETRIES = 3
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ALREADY_SIGNED = -5003
LOGIN_INVALID = frozenset((-100, -101, 10001, 1008, 10103, 10104))
ICONS = {
    "success": "✅",
    "already_complete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failed": "❌",
}
OUTCOME_LABELS = {
    "success": "✅成功",
    "already_complete": "☑️已完成",
    "skipped": "⏭️跳过",
    "failed": "❌失败",
}

CAPTCHA_DEFAULT_API = {
    "rrocr": "https://api.rrocr.com/api/recognize.html",
    "yescaptcha": "https://api.yescaptcha.com",
}
RROCR_ITEMID = "38888"
CAPTCHA_REFERER = "https://webstatic.mihoyo.com/"

# 默认仅原神开启，对齐上游 config.games.cn
DEFAULT_ENABLED = {"genshin"}

GAMES: List[Dict[str, Any]] = [
    {
        "key": "honkai2",
        "biz": "bh2_cn",
        "name": "崩坏学园2",
        "player": "玩家",
        "act_id": "e202203291431091",
        "signgame": "",
        "base": WEB_API,
        "sub": "",
        "referer": (
            "https://webstatic.mihoyo.com/bbs/event/signin/bh2/index.html?"
            "bbs_auth_required=true&act_id=e202203291431091"
            "&bbs_presentation_style=fullscreen&utm_source=bbs&utm_medium=mys&utm_campaign=icon"
        ),
        "origin": "https://webstatic.mihoyo.com",
    },
    {
        "key": "honkai3rd",
        "biz": "bh3_cn",
        "name": "崩坏3",
        "player": "舰长",
        "act_id": "e202306201626331",
        "signgame": "",
        "base": WEB_API,
        "sub": "",
        "referer": (
            "https://webstatic.mihoyo.com/bbs/event/signin/bh3/index.html?"
            "bbs_auth_required=true&act_id=e202306201626331"
            "&bbs_presentation_style=fullscreen&utm_source=bbs&utm_medium=mys&utm_campaign=icon"
        ),
        "origin": "https://webstatic.mihoyo.com",
    },
    {
        "key": "tears_of_themis",
        "biz": "nxx_cn",
        "name": "未定事件簿",
        "player": "律师",
        "act_id": "e202202251749321",
        "signgame": "",
        "base": WEB_API,
        "sub": "",
        "referer": (
            "https://webstatic.mihoyo.com/bbs/event/signin/nxx/index.html?"
            "bbs_auth_required=true&bbs_presentation_style=fullscreen"
            "&act_id=e202202251749321"
        ),
        "origin": "https://webstatic.mihoyo.com",
    },
    {
        "key": "genshin",
        "biz": "hk4e_cn",
        "name": "原神",
        "player": "旅行者",
        "act_id": "e202311201442471",
        "signgame": "hk4e",
        "base": WEB_API,
        "sub": "",
        "referer": "https://act.mihoyo.com/",
        "origin": "https://act.mihoyo.com",
    },
    {
        "key": "honkai_sr",
        "biz": "hkrpg_cn",
        "name": "崩坏：星穹铁道",
        "player": "开拓者",
        "act_id": "e202304121516551",
        "signgame": "",
        "base": WEB_API,
        "sub": "",
        "referer": "https://act.mihoyo.com/",
        "origin": "https://act.mihoyo.com",
    },
    {
        "key": "zzz",
        "biz": "nap_cn",
        "name": "绝区零",
        "player": "绳匠",
        "act_id": "e202406242138391",
        "signgame": "zzz",
        "base": NAP_API,
        "sub": "/zzz",
        "referer": "https://act.mihoyo.com/",
        "origin": "https://act.mihoyo.com",
    },
]

GAME_ALIASES = {
    "honkai2": "honkai2",
    "bh2": "honkai2",
    "崩坏学园2": "honkai2",
    "崩坏2": "honkai2",
    "honkai3rd": "honkai3rd",
    "bh3": "honkai3rd",
    "崩坏3": "honkai3rd",
    "tears_of_themis": "tears_of_themis",
    "tears": "tears_of_themis",
    "tot": "tears_of_themis",
    "nxx": "tears_of_themis",
    "未定事件簿": "tears_of_themis",
    "genshin": "genshin",
    "ys": "genshin",
    "hk4e": "genshin",
    "原神": "genshin",
    "honkai_sr": "honkai_sr",
    "sr": "honkai_sr",
    "hkrpg": "honkai_sr",
    "星穹铁道": "honkai_sr",
    "崩坏：星穹铁道": "honkai_sr",
    "zzz": "zzz",
    "nap": "zzz",
    "绝区零": "zzz",
}

SECRETS: List[str] = []


class SafeError(Exception):
    pass


def now_local() -> datetime:
    return datetime.now().astimezone()


def now_text() -> str:
    return now_local().strftime("%Y-%m-%d %H:%M:%S")


def clock() -> str:
    return now_local().strftime("%H:%M:%S")


def log(message: str) -> None:
    print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str, default: str = "") -> bool:
    return os.getenv(name, default).strip().lower() in TRUE_VALUES


def remember_secret(value: Optional[str]) -> None:
    text = (value or "").strip()
    if text and text not in SECRETS:
        SECRETS.append(text)


def redact(text: Any, limit: int = 160) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    for secret in sorted({item for item in SECRETS if item}, key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(
        r"(?i)(cookie|token|stoken|ltoken|authorization|session|signature|"
        r"device[_-]?id|cookie_token(?:_v2)?|validate|challenge)\s*[:=]\s*[^\s,;]+",
        "[敏感字段已隐藏]",
        value,
    )
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return value[:limit] if value else "未提供业务消息"


def random_string(n: int) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


def md5_hex(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def get_ds(web: bool = True) -> str:
    salt = SALT_WEB if web else SALT_APP
    i = str(int(time.time()))
    r = random_string(6)
    c = md5_hex("salt={}&t={}&r={}".format(salt, i, r))
    return "{},{},{}".format(i, r, c)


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
                "login_ticket",
                "device_id",
                "devicefp",
            }:
                remember_secret(value)
    return cookies


def cookie_header(cookies: Dict[str, str]) -> str:
    return "; ".join("{}={}".format(k, v) for k, v in cookies.items() if v)


def account_uid(cookies: Dict[str, str]) -> str:
    for key in ("account_id", "ltuid", "login_uid", "stuid", "ltuid_v2", "account_id_v2"):
        if cookies.get(key):
            return str(cookies[key])
    return ""


def account_mid(cookies: Dict[str, str]) -> str:
    for key in ("mid", "account_mid_v2", "ltmid_v2"):
        if cookies.get(key):
            return str(cookies[key])
    return ""


def validate_cookie_fields(cookies: Dict[str, str]) -> str:
    if cookies.get("cookie_token") or cookies.get("cookie_token_v2"):
        if account_uid(cookies):
            return "cookie_token"
    if cookies.get("stoken"):
        return "stoken"
    raise SafeError(
        "Cookie 缺少有效字段：需要 account_id/ltuid + cookie_token[_v2]，或含 stoken 的扫码 Cookie"
    )


def device_id_for(cookies: Dict[str, str]) -> str:
    raw = (
        cookies.get("device_id")
        or os.getenv("MIHOYOBBS_DEVICE_ID", "").strip()
        or os.getenv("DEVICE_ID", "").strip()
    )
    if raw:
        remember_secret(raw)
        return raw
    seed = cookie_header(cookies) or random_string(16)
    return str(uuid.uuid3(uuid.NAMESPACE_URL, seed))


def parse_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip() or str(default)
    try:
        value = int(raw)
    except ValueError as exc:
        raise SafeError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum)) from exc
    if value < minimum or value > maximum:
        raise SafeError("{} 必须是 {} 到 {} 的整数".format(name, minimum, maximum))
    return value


def load_accounts() -> List[str]:
    raw = os.getenv("MIHOYOBBS_COOKIE", "")
    if not raw.strip():
        alias = os.getenv("MIHOYO_COOKIE", "")
        if alias.strip():
            raw = alias
    accounts = [
        line.strip()
        for line in raw.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not accounts:
        raise SafeError(
            "未配置 MIHOYOBBS_COOKIE；请每行填写一个账号 Cookie"
            "（浏览器登录 act.mihoyo.com / 米游社后导出，或含 stoken 的扫码 Cookie）"
        )
    for cookie in accounts:
        remember_secret(cookie)
        validate_cookie_fields(parse_cookie(cookie))
    return accounts


def parse_games() -> List[Dict[str, Any]]:
    raw = os.getenv("MIHOYOBBS_GAMES", "").strip()
    if not raw:
        selected = set(DEFAULT_ENABLED)
    elif raw.lower() in {"all", "*", "全部"}:
        selected = {game["key"] for game in GAMES}
    else:
        selected = set()
        for part in re.split(r"[,;\s]+", raw):
            if not part:
                continue
            key = GAME_ALIASES.get(part.lower()) or GAME_ALIASES.get(part)
            if not key:
                raise SafeError(
                    "MIHOYOBBS_GAMES 含未知代号「{}」；可用 genshin/honkai2/honkai3rd/"
                    "tears_of_themis/honkai_sr/zzz 或 all".format(part)
                )
            selected.add(key)
    return [game for game in GAMES if game["key"] in selected]


def parse_blacklist() -> set:
    raw = os.getenv("MIHOYOBBS_BLACKLIST", "").strip()
    if not raw:
        return set()
    return {item.strip() for item in re.split(r"[,;\s]+", raw) if item.strip()}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("接口重定向已阻止，未转发凭据")


def http_json(
    method: str,
    url: str,
    headers: Dict[str, str],
    timeout: float,
    params: Optional[Dict[str, Any]] = None,
    body: Optional[Dict[str, Any]] = None,
    form: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    full_url = url
    data = None
    req_headers = dict(headers)
    if params:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        full_url = url + ("&" if "?" in url else "?") + query
    if form is not None:
        data = urllib.parse.urlencode(form).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json; charset=utf-8")
    request = urllib.request.Request(full_url, data=data, headers=req_headers, method=method.upper())
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise SafeError("请求过于频繁（HTTP 429）") from exc
        raise SafeError("接口返回 HTTP {}".format(exc.code)) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        reason_name = type(reason).__name__ if reason is not None else "网络错误"
        raise SafeError("网络请求失败（{}）".format(reason_name)) from exc
    except TimeoutError as exc:
        raise SafeError("网络请求超时") from exc
    if status < 200 or status >= 300:
        raise SafeError("接口返回 HTTP {}".format(status))
    if len(raw) > MAX_RESPONSE_BYTES:
        raise SafeError("接口响应超过安全上限")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SafeError("接口未返回有效 JSON") from exc
    if not isinstance(payload, dict):
        raise SafeError("接口 JSON 顶层结构无效")
    return payload


def web_headers(cookie_str: str, game: Dict[str, Any], device_id: str) -> Dict[str, str]:
    headers = {
        "Accept": "application/json, text/plain, */*",
        "DS": get_ds(web=True),
        "x-rpc-channel": "miyousheluodi",
        "Origin": game["origin"],
        "x-rpc-app_version": MIHOYOBBS_VERSION,
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 12; Unspecified Device) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Version/4.0 Chrome/103.0.5060.129 Mobile Safari/537.36 "
            "miHoYoBBS/{}".format(MIHOYOBBS_VERSION)
        ),
        "x-rpc-client_type": "5",
        "Referer": game["referer"],
        "Accept-Language": "zh-CN,en-US;q=0.8",
        "X-Requested-With": "com.mihoyo.hyperion",
        "Cookie": cookie_str,
        "x-rpc-device_id": device_id,
    }
    if game.get("signgame"):
        headers["x-rpc-signgame"] = game["signgame"]
        headers["X-Rpc-Signgame"] = game["signgame"]
    return headers


def refresh_cookie_token(cookies: Dict[str, str], timeout: float) -> Dict[str, str]:
    stoken = cookies.get("stoken") or ""
    uid = account_uid(cookies)
    mid = account_mid(cookies)
    if not stoken or not uid:
        raise SafeError("无法刷新 cookie_token：缺少 stoken 或账号 UID")
    remember_secret(stoken)
    parts = ["stuid={}".format(uid), "stoken={}".format(stoken)]
    if stoken.startswith("v2_"):
        if not mid:
            raise SafeError("v2 stoken 需要 mid 字段")
        parts.append("mid={}".format(mid))
    header_cookie = ";".join(parts)
    remember_secret(header_cookie)
    data = http_json(
        "GET",
        COOKIE_BY_STOKEN_URL,
        {
            "Cookie": header_cookie,
            "User-Agent": "okhttp/4.9.3",
            "x-rpc-app_version": MIHOYOBBS_VERSION,
            "x-rpc-client_type": "2",
            "x-rpc-verify_key": VERIFY_KEY,
            "DS": get_ds(web=False),
        },
        timeout,
    )
    if data.get("retcode") != 0:
        raise SafeError(
            "stoken 已失效（{}），请重新获取 Cookie".format(redact(data.get("message"), 40))
        )
    token = ((data.get("data") or {}) if isinstance(data.get("data"), dict) else {}).get("cookie_token")
    if not token:
        raise SafeError("刷新 cookie_token 失败：返回为空")
    remember_secret(str(token))
    updated = dict(cookies)
    updated["cookie_token"] = str(token)
    updated["account_id"] = uid
    updated["stuid"] = uid
    return updated


def prepare_web_cookie(cookies: Dict[str, str], timeout: float) -> Tuple[Dict[str, str], str]:
    """返回 (合并后的 cookies, 签到用 Cookie 头)。保留原 stoken 以便角色查询。"""
    working = dict(cookies)
    if working.get("cookie_token") or working.get("cookie_token_v2"):
        return working, cookie_header(working)
    if working.get("stoken"):
        working = refresh_cookie_token(working, timeout)
        merged = dict(cookies)
        merged.update(working)
        return merged, cookie_header(working)
    raise SafeError("Cookie 缺少可用来签到的字段")


def stoken_cookie(cookies: Dict[str, str]) -> Optional[str]:
    stoken = cookies.get("stoken")
    uid = account_uid(cookies)
    if not stoken or not uid:
        return None
    parts = ["stuid={}".format(uid), "stoken={}".format(stoken)]
    mid = account_mid(cookies)
    if stoken.startswith("v2_"):
        if not mid:
            return None
        parts.append("mid={}".format(mid))
    built = ";".join(parts)
    remember_secret(built)
    return built


def get_roles(
    game: Dict[str, Any],
    cookies: Dict[str, str],
    web_cookie: str,
    device_id: str,
    timeout: float,
) -> List[Tuple[str, str, str]]:
    """返回 [(nickname, uid, region), ...]。"""
    st_cookie = stoken_cookie(cookies)
    data: Optional[Dict[str, Any]] = None
    if st_cookie:
        try:
            data = http_json(
                "GET",
                BINDING_STOKEN_URL,
                {
                    "cookie": st_cookie,
                    "User-Agent": "okhttp/4.9.3",
                    "x-rpc-app_version": MIHOYOBBS_VERSION,
                    "x-rpc-client_type": "2",
                    "x-rpc-verify_key": VERIFY_KEY,
                    "DS": get_ds(web=False),
                },
                timeout,
                params={"game_biz": game["biz"]},
            )
        except SafeError:
            data = None
        if data is not None and data.get("retcode") not in (0, None) and data.get("retcode") != 0:
            data = None
    if data is None:
        data = http_json(
            "GET",
            BINDING_COOKIE_URL,
            web_headers(web_cookie, game, device_id),
            timeout,
            params={"game_biz": game["biz"]},
        )
    retcode = data.get("retcode")
    try:
        retcode_int = int(retcode) if retcode is not None else None
    except (TypeError, ValueError):
        retcode_int = None
    if retcode_int in LOGIN_INVALID:
        raise SafeError("Cookie 已失效，请重新获取")
    if retcode_int != 0:
        raise SafeError(
            "获取「{}」角色失败：{}".format(game["name"], redact(data.get("message"), 40))
        )
    items = ((data.get("data") or {}) if isinstance(data.get("data"), dict) else {}).get("list")
    roles: List[Tuple[str, str, str]] = []
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            nickname = str(item.get("nickname") or "").strip() or "角色"
            uid = str(item.get("game_uid") or "").strip()
            region = str(item.get("region") or "").strip()
            if uid and region:
                roles.append((nickname, uid, region))
    return roles


def luna_url(game: Dict[str, Any], path: str) -> str:
    return "{}/event/luna{}/{}".format(game["base"], game["sub"], path)


def get_awards(game: Dict[str, Any], cookie_str: str, device_id: str, timeout: float) -> List[Dict[str, Any]]:
    try:
        data = http_json(
            "GET",
            luna_url(game, "home"),
            web_headers(cookie_str, game, device_id),
            timeout,
            params={"lang": LANG, "act_id": game["act_id"]},
        )
    except SafeError:
        return []
    if data.get("retcode") != 0:
        return []
    awards = ((data.get("data") or {}) if isinstance(data.get("data"), dict) else {}).get("awards")
    return awards if isinstance(awards, list) else []


def award_text(awards: List[Dict[str, Any]], day_1based: int) -> str:
    if awards and 1 <= day_1based <= len(awards):
        item = awards[day_1based - 1]
        if isinstance(item, dict) and item.get("name"):
            return "「{}」x{}".format(item.get("name"), item.get("cnt", 1))
    return ""


def solve_captcha(gt: str, challenge: str, timeout: float) -> Optional[Dict[str, str]]:
    kind = os.getenv("MIHOYOBBS_CAPTCHA_TYPE", "rrocr").strip().lower() or "rrocr"
    key = os.getenv("MIHOYOBBS_CAPTCHA_KEY", "").strip()
    api = os.getenv("MIHOYOBBS_CAPTCHA_API", "").strip() or CAPTCHA_DEFAULT_API.get(kind, "")
    if not key or not api:
        return None
    remember_secret(key)
    try:
        if kind == "rrocr":
            data = http_json(
                "POST",
                api,
                {"User-Agent": "qinglong-mihoyobbs/1.0", "Accept": "application/json"},
                timeout,
                form={
                    "appkey": key,
                    "gt": gt,
                    "challenge": challenge,
                    "itemid": RROCR_ITEMID,
                    "referer": CAPTCHA_REFERER,
                },
            )
            if str(data.get("status")) == "0" or data.get("result") == "success":
                inner = data.get("data") or {}
                validate = (inner.get("validate") if isinstance(inner, dict) else None) or data.get("validate")
                new_challenge = (inner.get("challenge") if isinstance(inner, dict) else None) or challenge
                if validate:
                    remember_secret(str(validate))
                    return {"challenge": str(new_challenge), "validate": str(validate)}
            return None
        if kind == "yescaptcha":
            base = api.rstrip("/")
            created = http_json(
                "POST",
                base + "/createTask",
                {"Content-Type": "application/json", "User-Agent": "qinglong-mihoyobbs/1.0"},
                timeout,
                body={
                    "clientKey": key,
                    "task": {
                        "type": "GeetestTask",
                        "websiteURL": CAPTCHA_REFERER,
                        "gt": gt,
                        "challenge": challenge,
                    },
                },
            )
            task_id = created.get("taskId")
            if not task_id:
                return None
            for _ in range(30):
                time.sleep(2)
                got = http_json(
                    "POST",
                    base + "/getTaskResult",
                    {"Content-Type": "application/json", "User-Agent": "qinglong-mihoyobbs/1.0"},
                    timeout,
                    body={"clientKey": key, "taskId": task_id},
                )
                state = got.get("status")
                if state == "ready":
                    sol = got.get("solution") or {}
                    if isinstance(sol, dict) and sol.get("validate"):
                        remember_secret(str(sol["validate"]))
                        return {
                            "challenge": str(sol.get("challenge") or challenge),
                            "validate": str(sol["validate"]),
                        }
                    return None
                if state == "failed":
                    return None
            return None
    except SafeError:
        return None
    return None


def is_signed(
    game: Dict[str, Any],
    uid: str,
    region: str,
    cookie_str: str,
    device_id: str,
    timeout: float,
) -> Dict[str, Any]:
    data = http_json(
        "GET",
        luna_url(game, "info"),
        web_headers(cookie_str, game, device_id),
        timeout,
        params={"lang": LANG, "act_id": game["act_id"], "region": region, "uid": uid},
    )
    retcode = data.get("retcode")
    try:
        retcode_int = int(retcode) if retcode is not None else None
    except (TypeError, ValueError):
        retcode_int = None
    if retcode_int in LOGIN_INVALID:
        raise SafeError("Cookie 已失效，请重新获取")
    if retcode_int != 0:
        raise SafeError("获取签到信息失败：{}".format(redact(data.get("message"), 40)))
    payload = data.get("data")
    return payload if isinstance(payload, dict) else {}


def do_sign(
    game: Dict[str, Any],
    uid: str,
    region: str,
    cookie_str: str,
    device_id: str,
    timeout: float,
    retries: int,
) -> Dict[str, Any]:
    headers = web_headers(cookie_str, game, device_id)
    last: Dict[str, Any] = {}
    for attempt in range(1, retries + 1):
        last = http_json(
            "POST",
            luna_url(game, "sign"),
            headers,
            timeout,
            body={"act_id": game["act_id"], "region": region, "uid": uid},
        )
        retcode = last.get("retcode")
        try:
            retcode_int = int(retcode) if retcode is not None else None
        except (TypeError, ValueError):
            retcode_int = None
        payload = last.get("data") if isinstance(last.get("data"), dict) else {}
        need_captcha = retcode_int == 0 and int(payload.get("success") or 0) == 1
        if need_captcha and attempt < retries:
            gt = str(payload.get("gt") or "")
            challenge = str(payload.get("challenge") or "")
            solved = solve_captcha(gt, challenge, timeout) if gt and challenge else None
            if solved:
                validate = solved["validate"]
                headers = dict(headers)
                headers.update(
                    {
                        "x-rpc-challenge": solved["challenge"],
                        "x-rpc-validate": validate,
                        "x-rpc-seccode": "{}|jordan".format(validate),
                        "DS": get_ds(web=True),
                    }
                )
                time.sleep(random.randint(2, 6))
                continue
            break
        break
    return last


def empty_task_counts() -> Dict[str, int]:
    return {"success": 0, "already_complete": 0, "skipped": 0, "failed": 0}


def bump(details: Dict[str, Dict[str, int]], task: str, outcome: str) -> None:
    bucket = details.setdefault(task, empty_task_counts())
    if outcome not in bucket:
        outcome = "failed"
    bucket[outcome] += 1


def notification_enabled() -> bool:
    raw = os.getenv("QINGLONG_NOTIFY", "0").strip().lower()
    if raw in FALSE_VALUES:
        return False
    if raw in TRUE_VALUES:
        return True
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return False
    selectors = [item.lower() for item in re.split(r"[,;\s]+", selection.strip()) if item]
    if not selectors:
        return False
    if "*" in selectors:
        return True
    identities = (
        CATALOG_ID,
        "scripts/{}".format(SCRIPT_FILENAME),
        SCRIPT_FILENAME,
        "candidate.py",
        "mihoyobbs",
        "mihoyo",
    )
    return any(
        fnmatch.fnmatch(identity.lower(), selector)
        for selector in selectors
        for identity in identities
    )


def panel_sender():
    api = globals().get("QLAPI")
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    for module_name in ("QLAPI", "qinglong"):
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name != module_name:
                raise
            continue
        api = getattr(module, "QLAPI", module)
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    return None


def fallback_sender():
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
    else:
        sender = getattr(module, "send", None)
        if callable(sender):
            return sender
    directories = [os.getenv("QINGLONG_NOTIFY_DIR"), "/ql/data/scripts", "/ql/scripts"]
    for directory in filter(None, directories):
        path = Path(directory) / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_qinglong_mihoyobbs_notify", path)
            module = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
    return None


def send_notification(title: str, body: str, dry_run: bool) -> str:
    if dry_run:
        return "⏭️ 断网预演未发送"
    if not notification_enabled():
        return "⏭️ 当前脚本未启用通知"
    try:
        with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
            sender = panel_sender() or fallback_sender()
            if sender is None:
                return "⚠️ 通知渠道不可用"
            result = sender(title, body)
            if inspect.iscoroutine(result):
                result = asyncio.run(asyncio.wait_for(result, timeout=15))
            if result is False:
                return "⚠️ 通知发送失败"
    except (Exception, SystemExit):
        return "⚠️ 通知发送失败"
    return "✅ 已提交通知"


def counts_text(counts: Dict[str, int]) -> str:
    return "，".join(
        "{} {}".format(OUTCOME_LABELS[key], counts.get(key, 0))
        for key in ("success", "already_complete", "skipped", "failed")
    )


def run_game_for_account(
    game: Dict[str, Any],
    cookies: Dict[str, str],
    web_cookie: str,
    device_id: str,
    blacklist: set,
    dry_run: bool,
    timeout: float,
    retries: int,
    account_index: int,
    stage_no: int,
) -> Tuple[str, str, List[str]]:
    """返回 (聚合 outcome, 摘要, 明细行)。聚合优先 failed > success > already > skipped。"""
    name = game["name"]
    prefix = "[账号{}][阶段{}] {}".format(account_index, stage_no, name)
    stage_started = time.monotonic()
    if dry_run:
        log("{} {} 断网预演，跳过角色查询与签到（{:.2f}秒）".format(
            prefix, ICONS["skipped"], time.monotonic() - stage_started
        ))
        return "skipped", "{}：断网预演已跳过".format(name), []

    try:
        roles = get_roles(game, cookies, web_cookie, device_id, timeout)
    except SafeError as exc:
        message = redact(exc, 80)
        log("{} {} 获取角色失败：{}（{:.2f}秒）".format(
            prefix, ICONS["failed"], message, time.monotonic() - stage_started
        ))
        return "failed", "{}：{}".format(name, message), []

    if not roles:
        log("{} {} 未绑定角色（{:.2f}秒）".format(
            prefix, ICONS["skipped"], time.monotonic() - stage_started
        ))
        return "skipped", "{}：未绑定角色".format(name), []

    awards = get_awards(game, web_cookie, device_id, timeout)
    planned = len(roles)
    log("{} 计划为 {} 个角色签到".format(prefix, planned))
    outcomes: List[str] = []
    details: List[str] = []
    processed = 0
    for idx, (nickname, uid, region) in enumerate(roles, 1):
        item_started = time.monotonic()
        label = "{}「{}」UID {}".format(game["player"], nickname, uid)
        if uid in blacklist:
            outcome = "skipped"
            msg = "黑名单跳过"
            log("{} {} {} {}（{:.2f}秒）".format(
                prefix, ICONS[outcome], label, msg, time.monotonic() - item_started
            ))
            outcomes.append(outcome)
            details.append("{} {} {}".format(label, OUTCOME_LABELS[outcome], msg))
            processed += 1
            if processed % 10 == 0 or processed == planned:
                log("{} 进度 {}/{}（{:.0%}）".format(
                    prefix, processed, planned, processed / planned if planned else 1
                ))
            continue
        try:
            info = is_signed(game, uid, region, web_cookie, device_id, timeout)
            if info.get("first_bind"):
                outcome = "failed"
                msg = "首次绑定，请先在米游社手动签到一次"
            elif bool(info.get("is_sign")):
                total_days = int(info.get("total_sign_day") or 0)
                reward = award_text(awards, total_days) if total_days else ""
                outcome = "already_complete"
                msg = "今天已签到，本月累计{}天{}".format(
                    total_days, "，奖励{}".format(reward) if reward else ""
                )
            else:
                time.sleep(random.randint(1, 3))
                result = do_sign(game, uid, region, web_cookie, device_id, timeout, retries)
                try:
                    rc = int(result.get("retcode")) if result.get("retcode") is not None else None
                except (TypeError, ValueError):
                    rc = None
                payload = result.get("data") if isinstance(result.get("data"), dict) else {}
                if rc == 0 and int(payload.get("success") or 0) == 0:
                    total_days = int(info.get("total_sign_day") or 0) + 1
                    reward = award_text(awards, total_days)
                    outcome = "success"
                    msg = "签到成功{}".format("，奖励{}".format(reward) if reward else "")
                elif rc == ALREADY_SIGNED:
                    outcome = "already_complete"
                    msg = "今天已签到"
                elif rc == 0 and int(payload.get("success") or 0) == 1:
                    outcome = "failed"
                    msg = "触发验证码，本次签到失败"
                elif rc in LOGIN_INVALID:
                    outcome = "failed"
                    msg = "Cookie 已失效"
                else:
                    outcome = "failed"
                    msg = "签到失败：{}".format(redact(result.get("message"), 40))
        except SafeError as exc:
            outcome = "failed"
            msg = redact(exc, 80)
        icon = ICONS.get(outcome, ICONS["failed"])
        log("{} {} {} {}（{:.2f}秒）".format(
            prefix, icon, label, msg, time.monotonic() - item_started
        ))
        outcomes.append(outcome)
        details.append("{} {} {}".format(label, OUTCOME_LABELS.get(outcome, outcome), msg))
        processed += 1
        if processed % 10 == 0 or processed == planned:
            log("{} 进度 {}/{}（{:.0%}）".format(
                prefix, processed, planned, processed / planned if planned else 1
            ))
        if idx < planned:
            time.sleep(random.randint(1, 2))

    if any(item == "failed" for item in outcomes):
        agg = "failed"
    elif any(item == "success" for item in outcomes):
        agg = "success"
    elif any(item == "already_complete" for item in outcomes):
        agg = "already_complete"
    else:
        agg = "skipped"
    summary = "{}：{}".format(
        name,
        "；".join(details[:3]) + ("…" if len(details) > 3 else ""),
    )
    log("{} 完成 → {}（{:.2f}秒）".format(
        prefix, OUTCOME_LABELS[agg], time.monotonic() - stage_started
    ))
    return agg, summary, details


def run_account(
    index: int,
    total: int,
    cookie_raw: str,
    games: List[Dict[str, Any]],
    all_game_names: List[str],
    blacklist: set,
    dry_run: bool,
    timeout: float,
    retries: int,
) -> Dict[str, Any]:
    print("==== 账号 {}/{} 开始 ====".format(index, total), flush=True)
    started = time.monotonic()
    task_details = {name: empty_task_counts() for name in NOTIFICATION_TASKS}
    messages: List[str] = []
    identity = "账号{}".format(index)
    cookies = parse_cookie(cookie_raw)
    device_id = device_id_for(cookies)

    stage = 1
    stage_started = time.monotonic()
    log("[账号{}][阶段{}] 校验账号配置开始".format(index, stage))
    web_cookie = ""
    try:
        fmt = validate_cookie_fields(cookies)
        if dry_run:
            bump(task_details, CONFIG_TASK, "skipped")
            log(
                "[账号{}][阶段{}] {} 已校验 {}，断网预演未联网（{:.2f}秒）".format(
                    index, stage, ICONS["skipped"], fmt, time.monotonic() - stage_started
                )
            )
            messages.append("配置：断网预演通过（{}）".format(fmt))
        else:
            cookies, web_cookie = prepare_web_cookie(cookies, timeout)
            bump(task_details, CONFIG_TASK, "success")
            log(
                "[账号{}][阶段{}] {} 凭证准备完成（{}，{:.2f}秒）".format(
                    index, stage, ICONS["success"], fmt, time.monotonic() - stage_started
                )
            )
            messages.append("配置：凭证准备完成（{}）".format(fmt))
    except SafeError as exc:
        bump(task_details, CONFIG_TASK, "failed")
        msg = redact(exc, 80)
        messages.append("配置失败：{}".format(msg))
        log(
            "[账号{}][阶段{}] {} {}（{:.2f}秒）".format(
                index, stage, ICONS["failed"], msg, time.monotonic() - stage_started
            )
        )
        for name in all_game_names:
            bump(task_details, name, "skipped")
        elapsed = time.monotonic() - started
        print(
            "账号统计 · 总数：{}，{}，耗时 {:.2f} 秒".format(
                1 + len(all_game_names),
                counts_text(
                    {
                        key: sum(task_details[t][key] for t in NOTIFICATION_TASKS)
                        for key in empty_task_counts()
                    }
                ),
                elapsed,
            ),
            flush=True,
        )
        print("==== 账号 {}/{} 完成 ====".format(index, total), flush=True)
        return {
            "identity": identity,
            "failed": True,
            "task_details": task_details,
            "messages": messages,
            "elapsed": elapsed,
        }

    enabled_names = {game["name"] for game in games}
    for game in GAMES:
        stage += 1
        name = game["name"]
        if name not in enabled_names:
            bump(task_details, name, "skipped")
            log(
                "[账号{}][阶段{}] {} {} 未启用，已跳过".format(
                    index, stage, ICONS["skipped"], name
                )
            )
            continue
        if not dry_run and not web_cookie:
            bump(task_details, name, "failed")
            messages.append("{}：缺少可用 Cookie".format(name))
            continue
        outcome, summary, details = run_game_for_account(
            game,
            cookies,
            web_cookie,
            device_id,
            blacklist,
            dry_run,
            timeout,
            retries,
            index,
            stage,
        )
        bump(task_details, name, outcome)
        messages.append(summary)
        if details:
            identity_candidate = details[0].split(" ", 1)[0]
            if "「" in identity_candidate:
                # keep nickname from first role line elsewhere
                pass
        # 尝试用角色昵称作为身份
        for line in details:
            match = re.search(r"「([^」]+)」", line)
            if match:
                identity = match.group(1)
                break
        if not dry_run:
            time.sleep(random.randint(1, 3))

    elapsed = time.monotonic() - started
    totals = {
        key: sum(task_details[t][key] for t in NOTIFICATION_TASKS)
        for key in empty_task_counts()
    }
    failed = totals["failed"] > 0
    log(
        "[账号{}] 结果={}；身份={}；总任务={}，{}，耗时={:.2f}秒".format(
            index,
            "失败" if failed else ("断网预演" if dry_run else "成功"),
            identity,
            sum(totals.values()),
            counts_text(totals),
            elapsed,
        )
    )
    print(
        "账号统计 · 总数：{}，{}，耗时 {:.2f} 秒".format(
            sum(totals.values()), counts_text(totals), elapsed
        ),
        flush=True,
    )
    print("==== 账号 {}/{} 完成 ====".format(index, total), flush=True)
    return {
        "identity": identity,
        "failed": failed,
        "task_details": task_details,
        "messages": messages,
        "elapsed": elapsed,
    }


def merge_task_details(results: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    merged = {name: empty_task_counts() for name in NOTIFICATION_TASKS}
    for result in results:
        details = result.get("task_details") or {}
        for name in NOTIFICATION_TASKS:
            src = details.get(name) or empty_task_counts()
            for key in empty_task_counts():
                merged[name][key] += int(src.get(key, 0))
    return merged


def main(argv: Optional[List[str]] = None) -> int:
    _ = argv
    started = time.monotonic()
    started_at = now_text()
    dry_setting = os.getenv("MIHOYOBBS_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    dry_valid = not dry_setting or dry_setting in TRUE_VALUES | FALSE_VALUES

    print("==== {} 开始 ====".format(TITLE), flush=True)
    print("开始时间：{}".format(started_at), flush=True)
    print("运行模式：{}".format("断网预演" if dry_run else "正式签到"), flush=True)

    config_error = ""
    accounts: List[str] = []
    games: List[Dict[str, Any]] = []
    blacklist: set = set()
    timeout = DEFAULT_TIMEOUT
    retries = DEFAULT_RETRIES
    try:
        if not dry_valid:
            raise SafeError("MIHOYOBBS_DRY_RUN 必须是有效开关值")
        accounts = load_accounts()
        games = parse_games()
        blacklist = parse_blacklist()
        timeout = parse_int_env("MIHOYOBBS_TIMEOUT", DEFAULT_TIMEOUT, 3, 120)
        retries = parse_int_env("MIHOYOBBS_RETRIES", DEFAULT_RETRIES, 1, 8)
        if not games:
            raise SafeError("未选择任何游戏，请检查 MIHOYOBBS_GAMES")
    except SafeError as exc:
        config_error = str(exc)

    total = len(accounts)
    print("账号数量：{}".format(total), flush=True)
    if config_error:
        log("{} {}".format(ICONS["failed"], config_error))

    results: List[Dict[str, Any]] = []
    if not config_error:
        enabled = "、".join(game["name"] for game in games)
        log("已启用游戏：{}".format(enabled))
        all_names = [game["name"] for game in GAMES]
        for index, cookie in enumerate(accounts, 1):
            results.append(
                run_account(
                    index,
                    total,
                    cookie,
                    games,
                    all_names,
                    blacklist,
                    dry_run,
                    float(timeout),
                    retries,
                )
            )
            if index < total and not dry_run:
                time.sleep(random.randint(2, 5))

    task_details = merge_task_details(results)
    if config_error:
        task_details = {name: empty_task_counts() for name in NOTIFICATION_TASKS}
        bump(task_details, CONFIG_TASK, "failed")
        for name in NOTIFICATION_TASKS[1:]:
            bump(task_details, name, "skipped")

    task_totals = {
        key: sum(task_details[name][key] for name in NOTIFICATION_TASKS)
        for key in empty_task_counts()
    }
    task_total_count = sum(task_totals.values())
    account_failed = sum(1 for item in results if item.get("failed"))
    if config_error:
        account_failed = max(account_failed, 1 if total == 0 else total)

    if config_error:
        status = "configuration-error"
        final = "配置错误"
    elif dry_run and task_totals["failed"] == 0:
        status = "dry-run"
        final = "断网预演"
    elif task_totals["failed"] == 0 and account_failed == 0:
        status = "success"
        final = "成功"
    elif task_totals["success"] + task_totals["already_complete"] > 0:
        status = "partial-failure"
        final = "部分失败"
    else:
        status = "failure"
        final = "失败"

    footer, _ = random_text(dry_run=dry_run)
    account_line = "账号统计 · 总数：{}，✅成功 {}，☑️已完成 {}，⏭️跳过 {}，❌失败 {}".format(
        total,
        max(0, total - account_failed) if not config_error else 0,
        0,
        0,
        account_failed if not dry_run or config_error else 0,
    )
    # 账号层：成功=未失败账号；预演时全部视为预演通过
    if dry_run and not config_error:
        account_line = "账号统计 · 总数：{}，✅成功 0，☑️已完成 0，⏭️跳过 {}，❌失败 0".format(
            total, total
        )
    elif not config_error:
        account_success = total - account_failed
        account_line = "账号统计 · 总数：{}，✅成功 {}，☑️已完成 0，⏭️跳过 0，❌失败 {}".format(
            total, account_success, account_failed
        )
    else:
        account_line = "账号统计 · 总数：{}，✅成功 0，☑️已完成 0，⏭️跳过 0，❌失败 {}".format(
            total if total else 1, total if total else 1
        )

    task_line = "任务统计 · 总数：{}，✅成功 {}，☑️已完成 {}，⏭️跳过 {}，❌失败 {}".format(
        task_total_count,
        task_totals["success"],
        task_totals["already_complete"],
        task_totals["skipped"],
        task_totals["failed"],
    )

    notify_lines = [account_line, task_line]
    if config_error:
        notify_lines.append(config_error)
    for index, result in enumerate(results, 1):
        flag = "❌" if result.get("failed") else ("⏭️" if dry_run else "✅")
        notify_lines.append(
            "账号 {} {} {}；{}".format(
                index,
                flag,
                result.get("identity") or "账号{}".format(index),
                "；".join(result.get("messages") or [])[:200],
            )
        )
    for name in NOTIFICATION_TASKS:
        counts = task_details[name]
        notify_lines.append(
            "{}：成功 {}，已完成 {}，跳过 {}，失败 {}".format(
                name,
                counts["success"],
                counts["already_complete"],
                counts["skipped"],
                counts["failed"],
            )
        )
    notify_lines.append(footer)
    notify_body = "\n".join(notify_lines)
    notify_status = send_notification(TITLE, notify_body, dry_run=dry_run or not dry_valid)

    finished_at = now_text()
    elapsed = time.monotonic() - started
    print("📊 === 汇总统计 ===", flush=True)
    print(task_line, flush=True)
    print(account_line, flush=True)
    print("完成时间：{}".format(finished_at), flush=True)
    print("最终状态：{}".format(final), flush=True)
    print("通知状态：{}".format(notify_status), flush=True)
    if dry_run and not config_error:
        print("DRY_RUN_OK", flush=True)

    summary = {
        "task": TITLE,
        "catalogId": CATALOG_ID,
        "status": status,
        "dry_run": dry_run,
        "accounts": total,
        "success": task_totals["success"],
        "already_complete": task_totals["already_complete"],
        "skipped": task_totals["skipped"],
        "failed": task_totals["failed"],
        "task_details": task_details,
        "notification": notify_status,
        "startTime": started_at,
        "finishTime": finished_at,
        "elapsedSeconds": round(elapsed, 2),
        "exitCode": int(bool(config_error or account_failed or task_totals["failed"])),
    }
    print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )
    print(footer, flush=True)
    return int(summary["exitCode"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
