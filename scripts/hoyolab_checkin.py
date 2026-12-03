#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: HoYoLAB 多游戏每日签到
# cron: 25 8 * * *
# SPDX-License-Identifier: MIT
# Source: Jesewe/HoYoLAB-Auto-Check-In, main.py
# https://github.com/Jesewe/HoYoLAB-Auto-Check-In
# Upstream revision: f28e2860265afa9b7457b836590b2fa68f7b6687
# MIT License (upstream attribution retained above; input contains no copyright notice).
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
# qinglong-notification-tasks: 校验账号配置,查询公开角色身份,原神,崩坏：星穹铁道,崩坏3,绝区零,未定事件簿
"""HoYoLAB 国际服多游戏每日签到，使用 Python 标准库。

来源：oratis/gameclaw，gameclaw_skill/scripts/hoyolab_checkin.py。
角色查询参考同仓 account_status.py。奖励、完整 Cookie 和旧配置参考
Jesewe/HoYoLAB-Auto-Check-In。

登录 https://www.hoyolab.com ，在开发者工具的 Cookie 面板复制 ltoken_v2
和 ltuid_v2，或从本人签到请求复制完整 Cookie。HOYOLAB_ACCOUNTS 每个非空行
一个账号，支持 Cookie 片段、完整 Cookie 或「ltuid|ltoken」。
兼容 LTOKEN_V2 和 LTUID_V2，也可回退读取当前目录的 config.json。
HOYOLAB_GAMES 接受 all 或以空格、逗号或分号分隔的游戏：
genshin、starrail、honkai3rd、zzz、tears，兼容 gi、hsr、hi3、tot。
原有账号默认全部游戏。通过 config.json 或仅使用完整 Cookie（无凭据对）
配置时，请明确选择游戏。--games 优先，--accounts 使用从零开始的索引。
HOYOLAB_INFO_ONLY=1 或 --info-only 只查询。HOYOLAB_DRY_RUN=1 完全断网。
通知默认使用青龙。显式设置 HOYOLAB_NOTIFY_CHANNEL=discord 后，可使用
旧配置中的 Discord webhook，同样受 QINGLONG_NOTIFY 和脚本名单控制。

MIT License

Copyright (c) oratis/gameclaw contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import datetime
import fnmatch
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

TITLE = "HoYoLAB 多游戏每日签到"
CATALOG_ID = "a79010908be3c115"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
MAX_RESPONSE_BYTES = 1024 * 1024
GAME_ROLES_URL = "https://api-os-takumi.mihoyo.com/binding/api/getUserGameRolesByCookie"

GAMES = {
    "genshin": {
        "name": "原神",
        "act_id": "e202102251931481",
        "sign_url": "https://sg-hk4e-api.hoyolab.com/event/sol/sign",
        "info_url": "https://sg-hk4e-api.hoyolab.com/event/sol/info",
    },
    "starrail": {
        "name": "崩坏：星穹铁道",
        "act_id": "e202303301540311",
        "sign_url": "https://sg-public-api.hoyolab.com/event/luna/os/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/luna/os/info",
    },
    "honkai3rd": {
        "name": "崩坏3",
        "act_id": "e202110291205111",
        "sign_url": "https://sg-public-api.hoyolab.com/event/mani/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/mani/info",
    },
    "zzz": {
        "name": "绝区零",
        "act_id": "e202406031448091",
        "sign_url": "https://sg-act-nap-api.hoyolab.com/event/luna/zzz/os/sign",
        "info_url": "https://sg-act-nap-api.hoyolab.com/event/luna/zzz/os/info",
    },
    "tears": {
        "name": "未定事件簿",
        "act_id": "e202202281857121",
        "sign_url": "https://sg-public-api.hoyolab.com/event/luna/os/sign",
        "info_url": "https://sg-public-api.hoyolab.com/event/luna/os/info",
    },
}

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://act.hoyolab.com",
    "Referer": "https://act.hoyolab.com/",
    "x-rpc-app_version": "2.34.1",
    "x-rpc-client_type": "4",
    "x-rpc-language": "zh-cn",
}


GAME_ALIASES = dict(zip(GAMES, ("gi", "hsr", "hi3", "zzz", "tot")))
GAME_SLUGS = {alias: slug for slug, alias in GAME_ALIASES.items()}
CONFIG_TASK = "校验账号配置"
ROLES_TASK = "查询公开角色身份"
TASK_NAMES = (CONFIG_TASK, ROLES_TASK, *(game["name"] for game in GAMES.values()))
LEGACY_STATES = {
    "success": "success", "already_complete": "alreadyComplete",
    "skipped": "skipped", "failed": "failure",
}
COOKIE_KEYS = set(("ltoken_v2", "ltoken", "ltuid_v2", "ltuid", "account_id_v2", "account_id"))
CONFIG_PATH = Path("config.json")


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


class SafeError(Exception):
    """仅用于固定的脱敏错误说明。"""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise SafeError("命令行参数错误，请使用 --help 查看说明")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpClient:
    def __init__(self, timeout, dry_run):
        self.timeout = timeout
        self.dry_run = dry_run
        self.opener = None

    def request(self, method, url, headers=None, body=None, expect_json=True):
        if self.dry_run:
            raise SafeError("断网预演禁止发起网络请求")
        request_headers = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json;charset=UTF-8")
        try:
            request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
            if self.opener is None:
                self.opener = urllib.request.build_opener(NoRedirect())
            with self.opener.open(request, timeout=self.timeout) as response:
                status = response.getcode()
                if not 200 <= status < 300:
                    raise SafeError(f"HTTP 请求失败，状态 {status}")
                if not expect_json:
                    return status, None
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                charset = response.headers.get_content_charset() or "utf-8"
        except urllib.error.HTTPError as error:
            error.close()
            raise SafeError(f"HTTP 请求失败，状态 {error.code}") from None
        except (OSError, ValueError):
            raise SafeError("网络请求失败或超时") from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SafeError("响应体过大，已中止解析")
        try:
            payload = json.loads(raw.decode(charset))
        except (ValueError, LookupError, RecursionError):
            raise SafeError("响应不是有效 JSON") from None
        if not isinstance(payload, dict):
            raise SafeError("响应 JSON 结构异常")
        return status, payload


def clock():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def log(text):
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def truthy(name):
    return os.environ.get(name, "").strip().lower() in TRUE_VALUES


def printable(value):
    return "".join(c if c.isprintable() else " " for c in value)


def clean_identity(value, secrets, public_uid=False):
    if type(value) not in (str, int):
        return ""
    text = str(value)
    if not text.strip() or re.match(r"(?i)\s*bearer\s+", text):
        return ""
    # 已知凭据仍需隐藏，即使服务端把它写进了公开身份字段。
    if any(secret in text for secret in secrets if len(secret) >= 5) or text in secrets:
        return ""
    if not public_uid and re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", text):
        return ""
    return printable(text)


def clean_reward(value, secrets):
    if not isinstance(value, str):
        return ""
    text = value
    for secret in secrets:
        if secret and (len(secret) >= 5 or text == secret):
            text = text.replace(secret, "[已隐藏]")
    text = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", text)
    return printable(text).strip()[:100]


def parse_timeout():
    raw = os.environ.get("HOYOLAB_TIMEOUT", "30").strip() or "30"
    try:
        value = int(raw)
    except ValueError:
        raise SafeError("HOYOLAB_TIMEOUT 必须是整数秒") from None
    if not 5 <= value <= 120:
        raise SafeError("HOYOLAB_TIMEOUT 允许范围 5..120")
    return value


def parse_games(value):
    if isinstance(value, str):
        value = [part for part in re.split(r"[,;\s]+", value.strip()) if part]
    if not isinstance(value, list) or not value:
        raise SafeError("缺少游戏选择，请填写 HOYOLAB_GAMES、--games 或配置中的 games")
    if len(value) == 1 and isinstance(value[0], str) and value[0].lower() == "all":
        return list(GAMES)
    selected = []
    for item in value:
        slug = item.lower() if isinstance(item, str) else ""
        slug = GAME_SLUGS.get(slug, slug)
        if slug not in GAMES:
            raise SafeError("游戏代号无效，可使用 genshin、starrail、honkai3rd、zzz、tears 或 all")
        if slug not in selected:
            selected.append(slug)
    return selected


def read_config():
    try:
        with CONFIG_PATH.open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, RecursionError):
        raise SafeError("config.json 无法读取或不是有效 JSON") from None
    if not isinstance(config, dict):
        raise SafeError("config.json 顶层必须是对象")
    return config


def credential_parts(value):
    if not isinstance(value, str):
        return set()
    text = value.strip()
    parts = {text}
    if "|" in text and "=" not in text.split("|", 1)[0]:
        parts.update(part.strip() for part in text.split("|", 1))
    else:
        parts.update(item.split("=", 1)[1].strip() for item in text.split(";") if "=" in item)
    parts.discard("")
    return parts


def account_credentials(value):
    if not isinstance(value, str):
        raise SafeError("账号 Cookie 缺失或格式无效")
    text = value.strip()
    if not text or not text.isascii() or any(not c.isprintable() for c in text):
        raise SafeError("账号 Cookie 缺失或包含非法字符")
    if "|" in text and "=" not in text.split("|", 1)[0]:
        uid, token = (part.strip() for part in text.split("|", 1))
        if not re.fullmatch(r"[0-9]{5,20}", uid) or len(token) < 8 or ";" in token:
            raise SafeError("账号凭据格式无效，请检查 ltuid 与 ltoken")
        pair = f"ltoken_v2={token}; ltuid_v2={uid}"
        return pair, pair
    jar = {}
    for item in text.split(";"):
        if not item.strip():
            continue
        key, sep, val = item.strip().partition("=")
        if not sep or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", key.strip()):
            raise SafeError("账号 Cookie 格式无效，请复制完整的 Cookie 值")
        jar[key.strip().lower()] = val.strip()
    if not any(jar.values()):
        raise SafeError("账号 Cookie 缺少有效字段")
    token = jar.get("ltoken_v2") or jar.get("ltoken", "")
    uid = next((jar[key] for key in ("ltuid_v2", "ltuid", "account_id_v2", "account_id")
                if jar.get(key)), "")
    pair = None
    if len(token) >= 8 and re.fullmatch(r"[0-9]{5,20}", uid):
        pair = f"ltoken_v2={token}; ltuid_v2={uid}"
    if jar.keys() <= COOKIE_KEYS:
        if not pair:
            raise SafeError("账号缺少有效 ltoken_v2 或 ltuid_v2")
        return pair, pair
    return text, pair


def load_accounts(lines, ltoken, ltuid, config):
    if lines:
        return [{"cookie": line} for line in lines], False
    if ltoken or ltuid:
        if not ltoken or not ltuid:
            raise SafeError("兼容别名需同时提供 LTOKEN_V2 与 LTUID_V2")
        return [{"cookie": f"{ltuid}|{ltoken}"}], False
    accounts = config.get("accounts")
    if not isinstance(accounts, list) or not accounts:
        raise SafeError("未配置 HOYOLAB_ACCOUNTS、兼容别名或 config.json 账号")
    return accounts, True


def build_headers(cookie, game_slug=None):
    headers = dict(BASE_HEADERS)
    headers["Cookie"] = cookie
    if game_slug:
        headers["x-rpc-signgame"] = GAME_ALIASES[game_slug]
    return headers


def business_code(payload):
    code = payload.get("retcode")
    if type(code) is not int:
        raise SafeError("响应缺少有效业务状态码")
    return code


def business_error(code):
    if code in (-100, -10001):
        return SafeError("Cookie 无效或已过期")
    if code == -10002:
        return SafeError("账号未开通此游戏")
    if code in (-1002, -1071):
        return SafeError("触发频率限制，请稍后重试")
    if -99999 <= code <= 99999:
        return SafeError(f"接口返回非成功业务状态（业务码 {code}）")
    return SafeError("接口返回非成功业务状态")


def business_data(payload):
    code = business_code(payload)
    if code != 0:
        raise business_error(code)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise SafeError("响应缺少有效业务数据")
    return data


def fetch_roles(http, pair, secrets):
    _, payload = http.request("GET", GAME_ROLES_URL, headers=build_headers(pair))
    code = business_code(payload)
    if code != 0:
        raise business_error(code)
    data = payload.get("data")
    if data is not None and not isinstance(data, dict):
        raise SafeError("角色数据结构异常")
    roles = (data or {}).get("list")
    if roles is None:
        return ""
    if not isinstance(roles, list):
        raise SafeError("角色列表字段缺失或异常")
    identities = []
    for role in roles:
        if not isinstance(role, dict):
            continue
        nickname = clean_identity(role.get("nickname") or role.get("display_name")
                                  or role.get("username"), secrets)
        uid = clean_identity(role.get("game_uid") or role.get("uid"), secrets, public_uid=True)
        region = clean_identity(role.get("region_name") or role.get("region"), secrets)
        parts = [item for item in (nickname, f"UID={uid}" if uid else "", region) if item]
        if type(role.get("level")) is int:
            parts.append(f"Lv.{role['level']}")
        if parts:
            identities.append("/".join(parts))
    return "；".join(identities)


def count_label(value):
    if type(value) is int and 0 <= value <= 999999999:
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,9}", value):
        return value
    return "未返回"


def get_info(http, slug, headers, params, secrets, number, stage, phase):
    game = GAMES[slug]
    _, payload = http.request(
        "GET", game["info_url"] + "?" + urllib.parse.urlencode(params),
        headers=headers,
    )
    data = business_data(payload)
    signed = data.get("is_sign")
    if type(signed) is not bool:
        raise SafeError("签到状态字段缺失或异常")
    identities = []
    for key, name in (("nickname", "昵称"), ("username", "用户名"),
                      ("display_name", "显示名称"), ("uid", "UID"), ("game_uid", "游戏 UID")):
        identity = clean_identity(data.get(key), secrets, public_uid=key in ("uid", "game_uid"))
        if identity:
            identities.append(f"{name}={identity}")
    prefix = f"账号 {number} · 阶段 {stage} {game['name']} · {phase}"
    if identities:
        log(f"{prefix} · 官方账号 {' / '.join(identities)}")
    signed_label = "已签到" if signed else "未签到"
    detail = (f"今日{signed_label}，累计 {count_label(data.get('total_sign_day'))} 天，"
              f"漏签 {count_label(data.get('sign_cnt_missed'))} 天")
    today = data.get("today")
    if isinstance(today, str) and re.fullmatch(r"[0-9]{4}[-/][0-9]{2}[-/][0-9]{2}", today):
        detail += f"，日期 {today}"
    else:
        detail += "，日期未知"
    awards = data.get("awards") or data.get("rewards")
    if isinstance(awards, list):
        rewards = []
        for award in awards:
            if not isinstance(award, dict):
                continue
            name = clean_reward(award.get("name"), secrets)
            count = count_label(award.get("cnt", award.get("count")))
            if name and count != "未返回":
                rewards.append(f"{name} × {count}")
        if rewards:
            detail += "，奖励 " + "、".join(rewards)
    log(f"{prefix}：{detail}")
    return signed, detail


def checkin_game(http, slug, cookie, full_profile, secrets, number, stage, info_only):
    game = GAMES[slug]
    headers = build_headers(cookie, slug if full_profile else None)
    params = {"act_id": game["act_id"]}
    if full_profile:
        params["lang"] = "en-us"
        headers["x-rpc-language"] = "en-us"
    signed, detail = get_info(http, slug, headers, params, secrets, number, stage, "查询状态")
    if signed:
        return "already_complete", detail
    if info_only:
        return "success", detail
    _, payload = http.request(
        "POST", game["sign_url"] + "?" + urllib.parse.urlencode(params),
        headers=headers, body=params,
    )
    code = business_code(payload)
    if code not in (0, -5003):
        raise business_error(code)
    data = payload.get("data")
    if data is not None:
        if not isinstance(data, dict):
            raise SafeError("签到业务数据异常")
        success = data.get("success")
        if data.get("is_risk") or data.get("gt") or data.get("challenge") or success is False or success not in (None, 0, True):
            raise SafeError("签到触发验证或风险检查，请在官方页面处理")
    result = "接口确认今日已签到" if code == -5003 else "接口已受理，开始复核"
    log(f"账号 {number} · 阶段 {stage} {game['name']} · 提交签到：{result}")
    signed, verified = get_info(http, slug, headers, params, secrets, number, stage, "签到复核")
    if not signed:
        raise SafeError("签到后复核未签到，无法确认业务成功")
    if code == -5003:
        return "already_complete", verified
    return "success", "签到成功，" + verified


class AccountRunner:
    def __init__(self, number):
        self.number = number
        self.identity = ""
        self.status = "failure"
        self.results = []
        self.started = time.monotonic()

    def stage(self, number, task, action, execute):
        prefix = f"账号 {self.number} · 阶段 {number} {action}"
        log(f"{prefix}：开始")
        started = time.monotonic()
        try:
            state, detail = execute()
        except SafeError as error:
            state, detail = "failed", str(error)
        except Exception:
            state, detail = "failed", "未预期的本地错误，详情已隐藏"
        self.results.append((task, state, detail))
        icon = ICONS[LEGACY_STATES[state]]
        log(f"{prefix}：{icon} {detail}（{time.monotonic() - started:.2f} 秒）")
        return state

    def finish(self):
        stats = dict.fromkeys(LEGACY_STATES, 0)
        for _, state, _ in self.results:
            stats[state] += 1
        label = f"（{self.identity}）" if self.identity else ""
        log(
            f"账号 {self.number}{label} 统计：总任务 {len(self.results)}，"
            f"成功 {stats['success']}，已完成 {stats['already_complete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failed']}，"
            f"耗时 {time.monotonic() - self.started:.2f} 秒；状态 {self.status}"
        )


def run_account(runner, account, config_accounts, http, game_override, info_only, secrets):
    def configure():
        nonlocal cookie, pair, selected_games
        if not isinstance(account, dict):
            raise SafeError("账号索引无效或账号配置格式错误")
        cookie, pair = account_credentials(account.get("cookie"))
        if game_override is not None:
            selected_games = game_override
        elif config_accounts:
            selected_games = parse_games(account.get("games"))
        elif pair:
            selected_games = list(GAMES)
        else:
            raise SafeError("完整 Cookie 未包含凭据对，请明确选择要执行的游戏")
        return "success", "凭据格式与游戏选择已校验"

    def roles():
        if http.dry_run:
            return "skipped", "断网预演，跳过角色请求"
        if not pair:
            return "skipped", "未提供角色查询所需的 ltoken_v2 与 ltuid_v2"
        runner.identity = fetch_roles(http, pair, secrets)
        if runner.identity:
            log(f"账号 {runner.number} · 阶段 2 官方角色：{runner.identity}")
            return "success", "已查询公开角色"
        return "success", "未返回公开角色信息"

    cookie, pair, selected_games = None, None, []
    if runner.stage(1, CONFIG_TASK, CONFIG_TASK, configure) == "failed":
        return

    roles_state = runner.stage(2, ROLES_TASK, ROLES_TASK, roles)
    full_profile = config_accounts or cookie != pair
    outcomes = []
    for number, slug in enumerate(selected_games, 3):
        name = GAMES[slug]["name"]
        action = "查询签到信息" if info_only else "每日签到"

        def game_task():
            if http.dry_run:
                return "skipped", "断网预演，跳过 HoYoLAB 请求"
            if roles_state == "failed":
                return "skipped", "角色查询失败，本账号停止业务请求"
            return checkin_game(http, slug, cookie, full_profile, secrets, runner.number,
                                number, info_only)

        outcomes.append(runner.stage(number, name, f"{name} · {action}", game_task))
        if not http.dry_run and roles_state != "failed" and number != len(selected_games) + 2:
            time.sleep(1.5)

    if roles_state == "failed" or "failed" in outcomes:
        return
    if http.dry_run:
        runner.status = "dry-run"
    elif all(outcome == "already_complete" for outcome in outcomes):
        runner.status = "alreadyComplete"
    else:
        runner.status = "success"


def selected_accounts(accounts, indices):
    if not indices:
        return list(enumerate(accounts))
    # 同一账号索引只执行一次，避免重复提交签到。
    return [(index, accounts[index] if 0 <= index < len(accounts) else None)
            for index in dict.fromkeys(indices)]


def task_totals(runners, configuration_error):
    tasks = {name: dict.fromkeys(LEGACY_STATES, 0) for name in TASK_NAMES}
    if configuration_error:
        tasks[CONFIG_TASK]["failed"] += 1
    for runner in runners:
        for name, state, _ in runner.results:
            tasks[name][state] += 1
    return tasks


def task_line(name, counts):
    return (f"{name}：成功 {counts['success']}，已完成 {counts['already_complete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}")


def notification_body(account_line, config_error, tasks, runners):
    lines = [account_line]
    if config_error:
        lines.append("配置错误：" + config_error)
    lines.extend(task_line(name, counts) for name, counts in tasks.items())
    for runner in runners:
        lines.extend(f"账号 {runner.number} · {name}：{detail}"
                     for name, state, detail in runner.results
                     if state == "failed" or
                     (name not in (CONFIG_TASK, ROLES_TASK) and state != "skipped"))
    return "\n".join(lines)


PY_NOTIFY_RUNNER = r'''
import asyncio
import importlib
import importlib.util
import inspect
import json
import sys
from pathlib import Path

input_data = json.load(sys.stdin)
path = input_data["path"]
sys.path.insert(0, str(Path(path).parent) if path else input_data["directory"])
try:
    if path:
        spec = importlib.util.spec_from_file_location("qinglong_notify_adapter", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    else:
        module = importlib.import_module("notify")
    sender = getattr(module, "send", None)
except (Exception, SystemExit):
    sys.exit(3)
if not callable(sender):
    sys.exit(3)
try:
    result = sender(input_data["title"], input_data["body"])
    if inspect.isawaitable(result):
        result = asyncio.run(asyncio.wait_for(result, timeout=15))
except (Exception, SystemExit):
    sys.exit(1)
sys.exit(1 if result is False else 0)
'''

JS_NOTIFY_RUNNER = r'''
const fs = require('fs');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
let adapter, sender;
try {
  adapter = require(input.path);
  sender = typeof adapter === 'function' ? adapter : (adapter.sendNotify || adapter.send);
} catch (_) {
  process.exit(3);
}
if (typeof sender !== 'function') process.exit(3);
Promise.resolve()
  .then(() => sender.call(adapter, input.title, input.body))
  .then(result => process.exit(result === false ? 1 : 0))
  .catch(() => process.exit(1));
'''


def notification_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch in FALSE_VALUES:
        return False
    if switch not in TRUE_VALUES and switch != "auto":
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in TRUE_VALUES

    script = Path(__file__).resolve()
    identities = {
        CATALOG_ID,
        "hoyolab_checkin",
        "hoyolab_checkin.py",
        "scripts/hoyolab_checkin.py",
        "candidate.py",
        "54f1f8710298d67d",
        "task_54f1f871",
        "task_54f1f871.py",
        "scripts/task_54f1f871.py",
        script.name.lower(),
        "scripts/" + script.name.lower(),
    }
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            relative = script.relative_to(root).as_posix().lower()
        except ValueError:
            continue
        identities.update({relative, "scripts/" + relative})
    return any(
        fnmatch.fnmatchcase(identity, selector)
        for selector in re.split(r"[,;\s]+", selection.lower().strip())
        if selector
        for identity in identities
    )


def notify_via_panel(body):
    message = {"title": TITLE, "content": body}
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        api = globals().get("QLAPI")
        if api is None:
            api = getattr(builtins, "QLAPI", None)
        sender = getattr(api, "systemNotify", None)
        if not callable(sender):
            return "unavailable"
        # Determine the supported call shape before invoking the sender once.
        try:
            signature = inspect.signature(sender)
        except (ValueError, TypeError):
            result = sender(message)
        else:
            for args, kwargs in (((), message), ((message,), {}), ((TITLE, body), {})):
                try:
                    signature.bind(*args, **kwargs)
                except TypeError:
                    continue
                result = sender(*args, **kwargs)
                break
            else:
                return "unavailable"
        if inspect.isawaitable(result):
            result = asyncio.run(asyncio.wait_for(result, timeout=15))
    return "failed" if result is False else "sent"


def notification_paths(filename):
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        directories.insert(0, Path(configured))
    seen = set()
    for directory in directories:
        try:
            path = (directory.expanduser() / filename).resolve()
            if path not in seen and path.is_file():
                seen.add(path)
                yield str(path)
        except (OSError, RuntimeError, ValueError):
            continue


def run_notify_adapter(command, path, body):
    input_data = {
        "directory": str(Path(__file__).resolve().parent),
        "path": path,
        "title": TITLE,
        "body": body,
    }
    env = {
        name: value for name, value in os.environ.items()
        if not name.startswith("HOYOLAB_") and name not in {"LTOKEN_V2", "LTUID_V2"}
    }
    try:
        result = subprocess.run(
            command,
            input=json.dumps(input_data, ensure_ascii=False),
            encoding="utf-8",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=20,
            check=False,
        )
    except (OSError, ValueError):
        return "unavailable"
    except subprocess.SubprocessError:
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")


def notify_via_adapter(body):
    python_command = [sys.executable, "-B", "-c", PY_NOTIFY_RUNNER]
    for path in (None, *notification_paths("notify.py")):
        result = run_notify_adapter(python_command, path, body)
        if result != "unavailable":
            return result
    node = shutil.which("node")
    if node:
        for path in notification_paths("sendNotify.js"):
            result = run_notify_adapter([node, "-e", JS_NOTIFY_RUNNER], path, body)
            if result != "unavailable":
                return result
    return "unavailable"


def notify_via_discord(body, http, discord):
    webhook = discord.get("webhook_url") if isinstance(discord, dict) else None
    if not isinstance(webhook, str) or not re.fullmatch(
        r"https://discord\.com/api/webhooks/[0-9]{1,25}/[A-Za-z0-9_-]+", webhook
    ):
        return "unavailable"
    user_id = discord.get("user_id", "")
    if type(user_id) is int:
        user_id = str(user_id)
    users = [user_id] if isinstance(user_id, str) and re.fullmatch(r"[0-9]{1,25}", user_id) else []
    prefix = f"<@{users[0]}>\n" if users else ""
    limit = 2000 - len(prefix)
    if len(body) > limit:
        body = body[:limit - 1].rstrip() + "…"
    status, _ = http.request(
        "POST",
        webhook,
        body={"content": prefix + body, "allowed_mentions": {"parse": [], "users": users}},
        expect_json=False,
    )
    return "sent" if 200 <= status < 300 else "failed"


def deliver_notification(body, dry_run, http, channel, discord):
    try:
        if not notification_enabled():
            log("通知：⏭️ 全局关闭或本任务未被选择")
            return "disabled"
        if dry_run:
            log("通知：⏭️ 断网预演已生成脱敏总结")
            return "dry-run-skipped"
        if channel == "discord":
            result = notify_via_discord(body, http, discord)
        elif channel in ("qinglong", "panel", ""):
            result = notify_via_panel(body)
            if result == "unavailable":
                result = notify_via_adapter(body)
        else:
            result = "unavailable"
    except (Exception, SystemExit):
        result = "failed"
    if result == "sent":
        log("通知：✅ 脱敏总结已交给通知渠道")
        return "sent"
    log("通知：⚠️ 通知渠道不可用或投递失败，保留业务退出码")
    return "unavailable-or-failed"



def main():
    started, started_at = time.monotonic(), clock()
    dry_setting = os.environ.get("HOYOLAB_DRY_RUN", "0").strip().lower()
    dry_run = dry_setting in TRUE_VALUES
    dry_setting_valid = not dry_setting or dry_setting in TRUE_VALUES | FALSE_VALUES
    info_only = truthy("HOYOLAB_INFO_ONLY")
    channel = os.environ.get("HOYOLAB_NOTIFY_CHANNEL", "qinglong").strip().lower() or "qinglong"
    discord = {}
    http = HttpClient(timeout=30, dry_run=dry_run)
    config_error = None
    runners = []
    games = []
    help_requested = False
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{started_at}")
    log("阶段 0 参数配置：开始")
    try:
        if not dry_setting_valid:
            raise SafeError("HOYOLAB_DRY_RUN 配置无效，停止执行")
        parser = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                        add_help=False)
        parser.add_argument("-h", "--help", action="store_true", help="显示使用说明")
        parser.add_argument("--accounts", type=int, nargs="*", help="从零开始的账号索引")
        parser.add_argument("--games", nargs="*", help="覆盖游戏选择，可用空格分隔")
        parser.add_argument("--info-only", action="store_true", help="仅查询签到信息")
        args = parser.parse_args()
        if args.help:
            parser.print_help()
            help_requested = True
        else:
            info_only = info_only or args.info_only
            lines = [line for line in os.environ.get("HOYOLAB_ACCOUNTS", "").splitlines()
                     if line.strip()]
            ltoken = os.environ.get("LTOKEN_V2", "").strip()
            ltuid = os.environ.get("LTUID_V2", "").strip()
            use_config_accounts = not (lines or ltoken or ltuid)
            config = {}
            if use_config_accounts or channel == "discord":
                try:
                    config = read_config()
                except SafeError:
                    if use_config_accounts:
                        raise
                    log("Discord 配置无法读取，业务继续")
            discord = config.get("discord", {})
            http.timeout = parse_timeout()
            env_games = os.environ.get("HOYOLAB_GAMES", "").strip()
            game_selection = " ".join(args.games) if args.games else env_games
            game_override = parse_games(game_selection) if game_selection else None
            accounts, config_accounts = load_accounts(lines, ltoken, ltuid, config)
            selections = selected_accounts(accounts, args.accounts)
            secrets = {ltoken, ltuid} - {""}
            for account in accounts:
                if isinstance(account, dict):
                    secrets.update(credential_parts(account.get("cookie")))
            if isinstance(discord, dict):
                webhook = discord.get("webhook_url")
                if isinstance(webhook, str) and webhook:
                    secrets.update((webhook, webhook.rsplit("/", 1)[-1]))
                    secrets.discard("")
            secrets = sorted(secrets, key=len, reverse=True)
    except SafeError as error:
        config_error = str(error)
    except Exception:
        config_error = "无法解析配置，详情已隐藏"

    mode = ("预演开关无效" if not dry_setting_valid else "断网预演" if dry_run
            else "仅查询信息" if info_only else "真实签到")
    account_total = 0 if config_error or help_requested else len(selections)
    log(f"运行模式：{mode}；账号数：{account_total}")
    if config_error:
        log(f"阶段 0 参数配置：❌ {config_error}（{time.monotonic() - started:.2f} 秒）")
    else:
        log(f"阶段 0 参数配置：✅ 完成（{time.monotonic() - started:.2f} 秒）")
    if account_total:
        for position, (index, account) in enumerate(selections, 1):
            runner = AccountRunner(position)
            runners.append(runner)
            index_label = f"（配置索引 {index}）" if account is not None else ""
            log(f"账号 {position}{index_label}：开始")
            run_account(runner, account, config_accounts, http, game_override, info_only, secrets)
            runner.finish()
            if not dry_run and position != account_total:
                time.sleep(1)
        completed_names = {name for runner in runners for name, _, _ in runner.results}
        games = game_override or [slug for slug in GAMES if GAMES[slug]["name"] in completed_names]

    counts = {state: sum(runner.status == state for runner in runners)
              for state in ("success", "alreadyComplete", "failure", "dry-run")}
    succeeded = counts["success"] + counts["alreadyComplete"]
    failed = 1 if config_error else counts["failure"]
    status = (
        "configuration-error" if config_error
        else "help" if help_requested
        else "partial-failure" if failed and (succeeded or counts["dry-run"])
        else "failure" if failed
        else "dry-run" if dry_run
        else "success"
    )
    task_details = task_totals(runners, config_error)
    tasks = {legacy: sum(counts_by_task[state] for counts_by_task in task_details.values())
             for state, legacy in LEGACY_STATES.items()}
    tasks.update(total=sum(tasks.values()), failed=tasks["failure"])
    account_line = (f"任务统计：账号 {account_total}，成功 {succeeded}（含已完成 {counts['alreadyComplete']}），"
                    f"失败 {failed}，预演 {counts['dry-run']}；最终状态 {status}")
    body = notification_body(account_line, config_error, task_details, runners)
    notification = "disabled"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    if not help_requested:
        notify_stage = len(GAMES) + 3
        log(f"阶段 {notify_stage} 通知：开始")
        notification_started = time.monotonic()
        try:
            if dry_setting_valid:
                notification = deliver_notification((body + "\n" + _ql_run_footer), dry_run, http, channel, discord)
            else:
                log("通知：⏭️ 预演开关无效，跳过投递")
        except Exception:
            notification = "unavailable-or-failed"
            log("通知：⚠️ 适配器发现或调用失败，保留业务退出码")
        log(f"阶段 {notify_stage} 通知：结束（{time.monotonic() - notification_started:.2f} 秒）")

    finished_at = clock()
    elapsed = round(time.monotonic() - started, 2)
    log("--------------------------------------------------------")
    log(account_line)
    log(task_line("子任务统计", {
        "success": tasks["success"], "already_complete": tasks["alreadyComplete"],
        "skipped": tasks["skipped"], "failed": tasks["failure"],
    }) + f"，总数 {tasks['total']}")
    log(f"完成时间：{finished_at}；总耗时 {elapsed:.2f} 秒；通知状态 {notification}；最终状态 {status}")
    if status == "dry-run":
        log("DRY_RUN_OK：断网预演通过，凭据格式已检查，未执行网络请求或签到")
    elif status == "success":
        log("业务验证通过")
    exit_code = int(bool(failed))
    summary = {
        "task": TITLE, "catalogId": CATALOG_ID, "mode": "dry-run" if dry_run else "live",
        "status": status, "accounts": account_total, "success": succeeded,
        "alreadyComplete": counts["alreadyComplete"], "failure": failed, "failed": failed,
        "dryRun": counts["dry-run"], "configurationError": bool(config_error), "infoOnly": info_only,
        "games": games, "tasks": tasks, "task_details": task_details,
        "notification": notification, "startTime": started_at, "finishTime": finished_at,
        "durationSeconds": elapsed, "elapsedSeconds": elapsed, "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
