#!/usr/bin/env python3
# name: 夸克网盘签到
# cron: 58 10 * * *
# publish-path: scripts/task_352588bd.py
# qinglong-notification-tasks: 查询今日签到状态,签到,容量与会员信息核验,抽奖余额查询
"""夸克网盘签到、容量查询与可选抽奖余额查询。

来源 PLA888/kuake_qiandao main.py，提交 fdbaf547f0ca14f375759225122bace857b1eb6c。
兼容来源 Liu8Can/Quark_Auto_Check_In checkIn_Quark.py，
提交 903a79dffd4b1214914afd39d80ec104f518b2b0。
移动端可选 Cookie 来源 wunameor/Auto_Quary_Check_In checkIn_Quark.py，
提交 ecdffcdaa3410339026e2a36dbbb681c907fada1。
原始源码未附版权声明，沿用任务指定的 MIT 许可。

MIT License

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

QUARK_ACCOUNTS 每个非空行一个账号，格式为 kps|sign|vcode，仅拆分前两个 |。
登录本人夸克手机客户端，通过本人授权的 HTTPS 抓包查看
drive-m.quark.cn/1/clouddrive/capacity/growth/info 或 /sign 请求的
kps、sign、vcode 查询参数，URL 解码一次后填入同一行。凭据需来自同一账号，
失效后重新获取。保留单账号 QUARK_KPS、QUARK_SIGN、QUARK_VCODE 兼容输入。
也可逐行使用 url=抓包链接 或 kps=值;sign=值;vcode=值，并以 ;user=备注
区分账号。兼容 COOKIE_QUARK。链接仅用于本地提取参数，绝不直接请求。
需要携带移动端 Cookie 时，设置 QUARK_USE_MOBILE_COOKIE=1，并在命名字段行末
添加 ;cookie=同一账号的请求头原值。Cookie 内部的分号与等号原样保留。
上游多行配置需将同一账号的字段合为一行，kps、sign、vcode 单独填写。
旧的单行 cookie=值; kps=值&sign=值&vcode=值 也可使用。
兼容旧 18:13 任务的 QUARK_COOKIE，每个非空行填写完整网页 Cookie、pc|Cookie，
或 mobile|同一移动账号的配置。沿用旧时段时把青龙命令改为本入口，保留一个定时。
普通网页 Cookie 仅用于官网明确的网页协议，不自动改成移动账号重试。
网页会话协议参考 carlleilzj/Quark_CheckIn_QX（MIT），锁定提交
7a45a4da7185df0854c0f6c432066d5a93920c6a，未复用其平台适配或凭据采集程序。
QUARK_QUERY_BALANCE=1 额外查询抽奖余额。QUARK_DRY_RUN=1 完全断网预演。
SMTP_SERVER、SMTP_PORT（默认587）、EMAIL、PASSWORD 完整配置时启用邮箱通知，
465 使用隐式 TLS，其余端口必须支持 STARTTLS。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import fnmatch
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import random
import re
import smtplib
import ssl
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout, suppress
from datetime import datetime
from email.message import EmailMessage
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


TITLE = "夸克网盘签到"
CATALOG_ID = "352588bd2bb301df"
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}
TIMEOUT = 20
LIMIT = 262144
SECRETS = []
MOBILE_HOST = "drive-m.quark.cn"
GROWTH_INFO = "/1/clouddrive/capacity/growth/info"
GROWTH_SIGN = "/1/clouddrive/capacity/growth/sign"
CREDENTIAL_KEYS = ("kps", "sign", "vcode")
CREDENTIAL_VARS = ("QUARK_KPS", "QUARK_SIGN", "QUARK_VCODE")
TASK_NAMES = ("查询今日签到状态", "签到", "容量与会员信息核验", "抽奖余额查询")
OUTCOME_LABELS = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
OUTCOME_ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
MOBILE_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://drive-m.quark.cn/",
}
RETRY_HTTP_STATUS = {500, 502, 503, 504}
RESTRICTED_HTTP_STATUS = {401, 403, 418, 429, 451}
RESTRICTED_TEXT = re.compile(
    r"验证码|安全验证|人机验证|访问受限|频繁|限流|登录失效|请(?:先|重新)登录|"
    r"captcha|risk.control|unauthori[sz]ed|forbidden|too many requests|login required",
    re.I,
)
PHONE_PATTERN = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
PRIVATE_FIELD_PATTERN = re.compile(
    r"(?:authorization|cookie|token|session|password|device[_-]?id|kps|sign|vcode)\s*[:=]",
    re.IGNORECASE,
)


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


class AccessRestricted(TaskError):
    pass


class UncertainSign(TaskError):
    pass


def redact(value):
    text = str(value)
    for secret in sorted(set(SECRETS), key=len, reverse=True):
        if secret:
            text = text.replace(secret, "[凭据已隐藏]")
    text = PHONE_PATTERN.sub("[手机号已隐藏]", text)
    return " ".join(text.split())


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {redact(message)}", flush=True)


def switch(name, default=False):
    raw = os.getenv(name, "1" if default else "0").strip().lower()
    if raw in TRUE:
        return True
    if raw in FALSE:
        return False
    raise TaskError(f"{name} 需填写 1 或 0")


def numbered_setting(name, default, low, high):
    raw = os.getenv(name, str(default)).strip()
    if not re.fullmatch(r"[0-9]{1,4}", raw) or not low <= int(raw) <= high:
        raise TaskError(f"{name} 必须为 {low} 至 {high} 的整数")
    return int(raw)


def parse_web_line(line, mobile_enabled):
    mode, delimiter, value = line.partition("|")
    if delimiter and mode.strip().lower() == "mobile":
        if any(ord(char) < 32 for char in line):
            raise TaskError("移动账号配置含控制字符")
        return parse_account(value.strip(), mobile_enabled)
    cookie = value.strip(" ") if delimiter and mode.strip().lower() == "pc" else line.strip(" ")
    SECRETS.append(cookie)
    fields = [part.strip() for part in cookie.rstrip(";").split(";")]
    if (not cookie or any(not 32 <= ord(char) <= 126 for char in cookie)
            or not all(re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+=[^;]*", part) for part in fields)):
        raise TaskError("网页 Cookie 需为官方请求的完整 ASCII 键值，不含控制字符")
    SECRETS.extend(part.partition("=")[2] for part in fields)
    return {"pr": "ucpro", "fr": "pc"}, "", cookie


def accounts_from_env(use_mobile_cookie=False):
    legacy = tuple(os.getenv(name, "").strip() for name in CREDENTIAL_VARS)
    SECRETS.extend(legacy)
    SECRETS.extend(os.getenv(name, "") for name in ("QUARK_ACCOUNTS", "COOKIE_QUARK", "QUARK_COOKIE"))
    entries = []

    def read_lines(raw):
        return [line.rstrip("\r").strip(" ") for line in raw.split("\n") if line.strip()]

    if "QUARK_ACCOUNTS" in os.environ:
        name = "QUARK_ACCOUNTS"
    elif not any(legacy) and "COOKIE_QUARK" in os.environ:
        name = "COOKIE_QUARK"
    else:
        name = None
    if name:
        lines = read_lines(os.environ[name])
        if not lines:
            raise TaskError(f"{name} 未配置有效账号")
        entries.extend((line, False) for line in lines)
    elif any(legacy):
        entries.append((legacy, False))
    entries.extend((line, True) for line in read_lines(os.getenv("QUARK_COOKIE", "")))
    if not entries:
        raise TaskError("请配置 QUARK_ACCOUNTS、QUARK_COOKIE 或原有移动变量")
    accounts, seen = [], set()
    for entry, web_format in entries:
        try:
            account = parse_web_line(entry, use_mobile_cookie) if web_format else parse_account(entry, use_mobile_cookie)
        except TaskError as error:
            accounts.append(error)
            continue
        params, _, cookie = account
        key = (params["fr"], cookie if params["fr"] == "pc" else tuple(params[name] for name in CREDENTIAL_KEYS))
        if key not in seen:
            accounts.append(account)
            seen.add(key)
    return accounts


def query_credentials(query):
    credentials = {}
    for part in query.split("&"):
        key, _, field = part.partition("=")
        key = unquote(key, errors="strict")
        if key in CREDENTIAL_KEYS:
            if key in credentials or re.search(r"%(?![0-9a-fA-F]{2})", field):
                raise ValueError
            # 抓包查询字符串只解码百分号，保留字面加号。
            decoded = unquote(field, errors="strict")
            SECRETS.extend((field, decoded))
            credentials[key] = decoded
    return credentials


def captured_credentials(value):
    try:
        url = urlsplit(value)
        if (url.scheme != "https" or url.netloc.lower() != MOBILE_HOST
                or url.path not in {GROWTH_INFO, GROWTH_SIGN} or url.fragment):
            raise ValueError
        return query_credentials(url.query)
    except (ValueError, UnicodeError):
        raise TaskError("抓包链接无效或含重复凭据") from None


def mobile_cookie(value, enabled):
    cookie = value.strip()
    SECRETS.append(cookie)
    for item in cookie.split(";"):
        _, separator, value = item.partition("=")
        if separator:
            SECRETS.append(value.strip())
    if enabled and (not cookie or any(not 32 <= ord(char) <= 126 for char in cookie)):
        raise TaskError("移动端 Cookie 为空或含无效字符")
    return cookie if enabled else ""


def parse_account(entry, use_mobile_cookie=False):
    label = ""
    cookie = ""
    # 兼容旧版一行内将移动端查询参数拼接在 Cookie 之后的格式。
    compact = None if isinstance(entry, tuple) else re.fullmatch(
        r"(?i:cookie)\s*=\s*([^;]+);\s*((?:kps|sign|vcode)=[^;]*&[^;]*)", entry)
    if isinstance(entry, tuple):
        credentials = dict(zip(CREDENTIAL_KEYS, entry))
    elif compact:
        try:
            credentials = query_credentials(compact[2])
        except (ValueError, UnicodeError):
            raise TaskError("移动端查询参数无效或重复") from None
        cookie = mobile_cookie(compact[1], use_mobile_cookie)
    elif entry.count("|") >= 2 and not (
        entry.startswith("url=https://") or re.match(r"(?:kps|sign|vcode|user)\s*=[^|;]*;", entry)
    ):
        credentials = dict(zip(CREDENTIAL_KEYS, entry.split("|", 2)))
    else:
        match = re.search(r"(?:^|;)\s*cookie\s*=", entry, re.IGNORECASE)
        if match:
            cookie = mobile_cookie(entry[match.end():], use_mobile_cookie)
            entry = entry[:match.start()]
        fields = {}
        for part in entry.split(";"):
            if not part.strip():
                continue
            key, separator, field = part.partition("=")
            key = key.strip()
            if not separator or not key or key in fields:
                raise TaskError("账号字段格式无效或重复")
            fields[key] = field.strip()
            if key in CREDENTIAL_KEYS or key == "url" or key.lower() == "cookie":
                SECRETS.append(fields[key])
        credentials = captured_credentials(fields["url"]) if "url" in fields else {}
        credentials.update({key: fields[key] for key in CREDENTIAL_KEYS if key in fields})
        label = fields.get("user", "")
    SECRETS.extend(credentials.values())
    if any(not credentials.get(key, "").strip() or not credentials[key].isprintable()
           for key in CREDENTIAL_KEYS):
        raise TaskError("凭据缺失或格式无效，需填写同一账号的 kps、sign、vcode")
    return {"pr": "ucpro", "fr": "android", **credentials}, label, cookie


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(host, endpoint, params, payload=None, *, fresh=False, cookie="", timeout=TIMEOUT):
    growth = host == MOBILE_HOST and endpoint in {GROWTH_INFO, GROWTH_SIGN}
    reward_query = host == "coral2.quark.cn" and endpoint == "/currency/v1/queryBalance" and payload is None
    if (not growth and not reward_query) or (cookie and not growth):
        raise TaskError("请求不在相应认证的官方接口范围")

    url = f"https://{host}{endpoint}?{urlencode(params)}"
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if cookie and growth:
        if params.get("fr") == "pc":
            headers.update(
                Cookie=cookie,
                **{"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/plain, */*"},
            )
        else:
            headers.update(MOBILE_HEADERS, Cookie=cookie)
    if fresh:
        headers["Cache-Control"] = "no-cache"
    request = Request(url, data=body, headers=headers)
    attempts = 3 if payload is None else 1
    for attempt in range(1, attempts + 1):
        started = time.monotonic()
        try:
            with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
                if response.status != 200:
                    raise TaskError("HTTP 状态异常")
                raw = response.read(LIMIT + 1)
            break
        except HTTPError as error:
            with suppress(OSError, KeyError):
                error.close()
            if 300 <= error.code < 400 or error.code in RESTRICTED_HTTP_STATUS:
                raise AccessRestricted("夸克官方要求重新登录、验证或暂时限制了访问") from None
            failure = f"HTTP 请求失败，状态码 {error.code}"
            transient = error.code in RETRY_HTTP_STATUS
        except (URLError, OSError, IncompleteRead):
            failure = "网络请求失败或超时"
            transient = True
        if attempt == attempts or not transient:
            error_type = UncertainSign if payload is not None and transient else TaskError
            raise error_type(failure)
        log(f"⚠️ 只读请求第 {attempt}/{attempts} 次失败，{failure}，耗时 {time.monotonic() - started:.2f} 秒")
        time.sleep(2 ** (attempt - 1) + random.uniform(0, 1))
    response_error = UncertainSign if payload is not None else TaskError
    if len(raw) > LIMIT:
        raise response_error("响应超过大小限制")
    try:
        content = json.loads(raw)
    except (ValueError, UnicodeError):
        if RESTRICTED_TEXT.search(raw.decode("utf-8", errors="ignore")):
            raise AccessRestricted("夸克官方要求重新登录、验证或暂时限制了访问") from None
        raise response_error("响应不是有效 JSON") from None
    if isinstance(content, dict) and any(
        isinstance(content.get(key), str) and RESTRICTED_TEXT.search(content[key])
        for key in ("msg", "message", "error")
    ):
        raise AccessRestricted("夸克官方要求重新登录、验证或暂时限制了访问")
    code = content.get("code") if isinstance(content, dict) else None
    if type(code) is int and code in RESTRICTED_HTTP_STATUS:
        raise AccessRestricted("夸克官方要求重新登录、验证或暂时限制了访问")
    if type(code) is not int or code != 0:
        raise response_error("业务状态未确认成功，请检查凭据或接口状态")
    data = content.get("data")
    if not isinstance(data, dict):
        raise response_error("业务数据格式异常")
    return data


def number(data, field):
    value = data.get(field)
    if not valid_number(value):
        raise TaskError(f"业务字段 {field} 缺失或无效")
    return value


def valid_number(value):
    return type(value) in (int, float) and 0 <= value <= sys.float_info.max


def human_unit(value):
    units = ("MB", "GB", "TB", "PB", "EB")
    value /= 1024 ** 2
    index = 0
    while value >= 1024 and index < len(units) - 1:
        value /= 1024
        index += 1
    return f"{value:.2f} {units[index]}"


def print_identity(data):
    # 仅接受公开身份字段，不回显完整响应及设备、会话字段。
    for key in ("nickname", "username", "display_name", "uid"):
        value = data.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            print_public_value(f"账号身份 {key}", str(value))


def public_value_is_safe(value):
    return (value.strip() and value.isprintable() and not PHONE_PATTERN.search(value)
            and not PRIVATE_FIELD_PATTERN.search(value)
            and not any(secret in value for secret in SECRETS if secret))


def print_public_value(label, value):
    if public_value_is_safe(value):
        print(f"[{datetime.now():%H:%M:%S}] {label} = {value}", flush=True)


def checkin(params, cookie="", *, timeout=TIMEOUT):
    data = request_json(MOBILE_HOST, GROWTH_SIGN, params, {"sign_cyclic": True}, cookie=cookie, timeout=timeout)
    try:
        reward = number(data, "sign_daily_reward")
    except TaskError:
        raise UncertainSign("签到回执没有明确奖励字段") from None
    print_identity(data)
    return reward


def growth_info(params, cookie="", *, fresh=False, timeout=TIMEOUT):
    if cookie and params.get("fr") != "pc":
        params = dict(params, sign_cyclic="true", __t=str(time.time_ns() // 1_000_000))
    data = request_json(MOBILE_HOST, GROWTH_INFO, params, fresh=fresh, cookie=cookie, timeout=timeout)
    print_identity(data)
    cap = data.get("cap_sign")
    if not isinstance(cap, dict) or type(cap.get("sign_daily")) is not bool:
        raise TaskError("容量接口未返回明确的今日签到状态")
    return data, cap


def user_info(data, cap):
    if not cap["sign_daily"]:
        raise TaskError("容量接口未确认今日已签到")
    total = number(data, "total_capacity")
    used = number(data, "use_capacity")
    expires = number(data, "super_vip_exp_at")
    reward = number(cap, "sign_daily_reward")
    progress = number(cap, "sign_progress")
    member = data.get("member_type")
    if not isinstance(member, (str, int)) or isinstance(member, bool):
        if type(data.get("88VIP")) is not bool:
            raise TaskError("会员类型字段缺失或无效")
        member = "88VIP" if data["88VIP"] else "普通用户"
    if not public_value_is_safe(str(member)):
        member = "未展示"
    try:
        expiry = datetime.fromtimestamp(expires / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError, OSError):
        raise TaskError("会员过期时间无效") from None
    ratio = f"{used / total * 100:.2f}%" if total else "总容量为零"
    target = cap.get("sign_target")
    if valid_number(target):
        progress = f"{progress}/{target}"
    message = (f"今日已签到，获得容量 {human_unit(reward)}，签到进度 {progress}；"
               f"会员类型 {member}，过期时间 {expiry}，总计容量 {human_unit(total)}，"
               f"使用容量 {human_unit(used)}，使用百分比 {ratio}")
    composition = data.get("cap_composition")
    accumulated = composition.get("sign_reward") if isinstance(composition, dict) else None
    if valid_number(accumulated):
        message += f"，签到累计容量 {human_unit(accumulated)}"
    return message


def query_balance(params, *, timeout=TIMEOUT):
    data = request_json("coral2.quark.cn", "/currency/v1/queryBalance", {
        "moduleCode": "1f3563d38896438db994f118d4ff53cb", "kps": params["kps"]}, timeout=timeout)
    print_identity(data)
    values = []
    for key in ("balance", "currencyBalance", "availableBalance", "totalBalance"):
        if key in data:
            values.append(f"{key}={number(data, key)}")
    if not values:
        raise TaskError("余额字段未识别，需根据脱敏接口证据适配")
    return "抽奖余额查询成功，" + "，".join(values)


def notify_selected():
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    script = Path(__file__).resolve()
    names = {CATALOG_ID, script.name, script.as_posix(),
             "task_352588bd.py", "scripts/task_352588bd.py",
             "18c47e12eda9864c", "scripts/quark_signin.py", "quark_signin.py", "quark_signin"}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(script.relative_to(root).as_posix())
        except ValueError:
            pass
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in selectors if pattern for name in names)


async def await_notification(result):
    return await asyncio.wait_for(result, timeout=30)


def notification_status(result):
    return "发送失败" if result is False else "已发送"


NOTIFY_RUNNER = """
import asyncio
import importlib
import importlib.util
import inspect
import sys

kind, target, script_dir, title = sys.argv[1:]
body = sys.stdin.buffer.read().decode("utf-8")
sys.path.insert(0, script_dir)
try:
    if kind == "panel":
        module = importlib.import_module("QLAPI")
        api = getattr(module, "QLAPI", module)
        send = getattr(api, "systemNotify", None)
    else:
        spec = importlib.util.spec_from_file_location("notify", target)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        send = getattr(module, "send", None)
except Exception:
    sys.exit(3)
if not callable(send):
    sys.exit(3)
try:
    result = send(title, body)
    if inspect.isawaitable(result):
        async def resolved():
            return await result
        result = asyncio.run(resolved())
except BaseException:
    sys.exit(1)
sys.exit(1 if result is False else 0)
"""


def qinglong_notify(body):
    try:
        panel_send = getattr(QLAPI, "systemNotify", None)
    except NameError:
        panel_send = None
    excluded = {"QUARK_ACCOUNTS", "COOKIE_QUARK", "QUARK_COOKIE", "EMAIL", "PASSWORD", *CREDENTIAL_VARS}
    if callable(panel_send):
        held = {name: os.environ.pop(name) for name in excluded if name in os.environ}
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                result = panel_send(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
            return notification_status(result)
        finally:
            os.environ.update(held)

    notify_env = {key: value for key, value in os.environ.items() if key not in excluded}
    script_dir = str(Path(__file__).resolve().parent)

    def run_adapter(command):
        try:
            result = subprocess.run(command, env=notify_env, input=body.encode("utf-8"),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=30, check=False)
        except FileNotFoundError:
            return None
        except (OSError, subprocess.TimeoutExpired):
            return "发送失败"
        if result.returncode == 3:
            return None
        return notification_status(result.returncode == 0)

    result = run_adapter([sys.executable, "-c", NOTIFY_RUNNER, "panel", "", script_dir, TITLE])
    if result is not None:
        return result

    paths = []
    override = os.getenv("QINGLONG_NOTIFY_DIR")
    if override:
        paths.append(Path(override))
    paths.extend([Path("/ql/data/scripts"), Path("/ql/scripts")])
    python_files = []
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            python_files.append(Path(spec.origin))
    except (ImportError, ValueError):
        pass
    python_files.extend(root / "notify.py" for root in paths)
    for file in dict.fromkeys(python_files):
        if file.is_file():
            result = run_adapter([sys.executable, "-c", NOTIFY_RUNNER, "file", str(file),
                                  script_dir, TITLE])
            if result is not None:
                return result
    js_runner = """
let send;
try { send = require(process.argv[1]).sendNotify; }
catch (_) { process.exit(3); }
if (typeof send !== 'function') process.exit(3);
Promise.resolve().then(() => send(process.argv[2], require('fs').readFileSync(0, 'utf8')))
  .then(result => process.exit(result === false ? 1 : 0), () => process.exit(1));
"""
    for root in paths:
        file = root / "sendNotify.js"
        if file.is_file():
            result = run_adapter(["node", "-e", js_runner, str(file), TITLE])
            if result is not None:
                return result
    return "通知模块不可用"


def email_notify(body):
    names = ("SMTP_SERVER", "EMAIL", "PASSWORD")
    values = [os.getenv(name, "") for name in names]
    if not any(values):
        return "未配置"
    if not all(values):
        return "配置不完整"
    host, email, password = values
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        message = EmailMessage()
        message["From"] = message["To"] = email
        message["Subject"] = TITLE
        message.set_content(body)
        context = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=TIMEOUT)
        with server:
            if port != 465:
                server.starttls(context=context)
            server.login(email, password)
            server.send_message(message)
        return "已发送"
    except Exception:
        return "发送失败或配置无效"


def official_owner(data):
    uid = data.get("uid")
    return str(uid) if type(uid) in (int, str) and re.fullmatch(r"[1-9][0-9]{3,24}", str(uid)) else ""


def run_account(index, account, dry_run, extra, *, owners=None, timeout=TIMEOUT, delay=0):
    started = time.monotonic()
    stages = TASK_NAMES if extra else TASK_NAMES[:-1]
    outcomes = {}
    log(f"账号 {index} 开始")
    invalid_account = isinstance(account, TaskError)
    if not invalid_account:
        params, label, cookie = account
        if timeout is None:
            timeout = 15 if params.get("fr") == "pc" else TIMEOUT
        print_public_value(f"账号 {index} 本地备注", label)
    info = None
    submitted_reward = None
    sign_pending = False
    restriction = False
    duplicate = False
    if not invalid_account and not dry_run and delay:
        seconds = random.randint(0, delay)
        log(f"账号 {index} 错峰等待 {seconds} 秒")
        time.sleep(seconds)
    for stage, label in enumerate(stages, 1):
        step_start = time.monotonic()
        log(f"账号 {index} 阶段 {stage}/{len(stages)} {label} 开始")
        result = "success"
        try:
            if invalid_account:
                if stage == 1:
                    raise account
                result, message = "skipped", "账号凭据检查失败"
            elif dry_run:
                result, message = "skipped", "预演完成，未发送请求"
            elif restriction:
                result, message = "skipped", "官方访问受限，同账号后续请求已停止"
            elif stage == 1:
                info = growth_info(params, cookie, timeout=timeout)
                message = "已核验今日状态，已签到" if info[1]["sign_daily"] else "已核验今日状态，未签到"
            elif stage in (2, 3) and info is None:
                result, message = "skipped", "今日状态未核验"
            elif stage == 2:
                uid = official_owner(info[0])
                duplicate = bool(uid and owners is not None and uid in owners)
                if uid and owners is not None:
                    owners.add(uid)
                if info[1]["sign_daily"]:
                    result, message = "already_complete", "今日已签到，跳过重复提交"
                elif duplicate:
                    result, message = "skipped", "本轮已处理同一官方账号，跳过重复提交"
                else:
                    submitted_reward = checkin(params, cookie, timeout=timeout)
                    sign_pending = True
                    message = "签到接口已返回奖励，等待复查"
            elif stage == 3 and duplicate and not info[1]["sign_daily"]:
                result, message = "skipped", "同一官方账号已处理，不重复请求"
            elif stage == 3:
                confirmed = info if info[1]["sign_daily"] else growth_info(params, cookie, fresh=True, timeout=timeout)
                message = user_info(*confirmed)
                if sign_pending:
                    if submitted_reward is None:
                        sign_message = "提交回执不明，回读确认今日已签到"
                        outcomes[TASK_NAMES[1]] = ("already_complete", sign_message)
                    else:
                        sign_message = f"签到成功，获得容量 {human_unit(submitted_reward)}"
                        outcomes[TASK_NAMES[1]] = ("success", sign_message)
                    message = f"{sign_message}；{message}"
            elif params["fr"] == "pc" or duplicate or info is None:
                result, message = "skipped", "仅对当前有效移动账号执行抽奖余额查询"
            else:
                message = query_balance(params, timeout=timeout)
            if stage == 2 and sign_pending:
                log(f"账号 {index} {label} {message}")
            else:
                log(f"{OUTCOME_ICONS[result]} 账号 {index} {label} {message}")
        except UncertainSign as error:
            sign_pending = True
            message = f"签到提交结果不确定，{error}，仅复查今日状态"
            log(f"⚠️ 账号 {index} {message}")
        except TaskError as error:
            restriction = isinstance(error, AccessRestricted)
            result, message = "failed", str(error)
            log(f"❌ 账号 {index} {label} 失败，{message}")
        except Exception:
            result, message = "failed", "处理异常，已隐藏异常详情"
            log(f"❌ 账号 {index} {label} {message}")
        if stage == 2 and sign_pending:
            outcomes[label] = ("failed", "复查未确认签到成功")
        else:
            outcomes[label] = (result, message)
        log(f"账号 {index} 阶段 {stage} 耗时 {time.monotonic() - step_start:.2f} 秒")

    counts = dict.fromkeys(OUTCOME_LABELS, 0)
    for result, _ in outcomes.values():
        counts[result] += 1
    stats = {"account": index, "total": len(stages), "success": counts["success"],
             "alreadyComplete": counts["already_complete"], "skipped": counts["skipped"],
             "failed": counts["failed"], "elapsedSeconds": round(time.monotonic() - started, 3)}
    log(f"账号 {index} 统计 总任务 {stats['total']}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}，耗时 {stats['elapsedSeconds']} 秒")
    return stats, outcomes


def run():
    started = time.monotonic()
    start_time = datetime.now().isoformat(timespec="seconds")
    dry_run = os.getenv("QUARK_DRY_RUN", "").strip().lower() in TRUE
    mode = "离线预演" if dry_run else "正式运行"
    SECRETS[:] = [os.getenv(name, "") for name in ("PASSWORD", "EMAIL")]
    log(f"========== {TITLE} ==========")
    log(f"🚀 开始时间 {start_time} | 运行模式 {mode}")
    results = []
    account_outcomes = []
    config_message = ""
    try:
        dry_run = switch("QUARK_DRY_RUN")
        extra = switch("QUARK_QUERY_BALANCE")
        accounts = accounts_from_env(switch("QUARK_USE_MOBILE_COOKIE"))
        timeout = numbered_setting("QUARK_TIMEOUT_SECONDS", TIMEOUT, 3, 60) if "QUARK_TIMEOUT_SECONDS" in os.environ else None
        delay = numbered_setting("QUARK_RANDOM_DELAY_MAX_SECONDS", 0, 0, 3600)
    except TaskError as error:
        accounts = []
        config_message = redact(error)
        log(f"❌ 配置错误 {config_message}")
    log(f"账号数量 {len(accounts)}")
    configuration_error = bool(config_message) or any(isinstance(account, TaskError) for account in accounts)
    owners = set()
    for index, account in enumerate(accounts, 1):
        stats, outcomes = run_account(index, account, dry_run, extra, owners=owners, timeout=timeout, delay=delay)
        results.append(stats)
        account_outcomes.append(outcomes)
    failed = sum(item["failed"] > 0 for item in results)
    validated = len(results) - failed if dry_run else 0
    successful = 0 if dry_run else len(results) - failed
    exit_code = int(configuration_error or failed > 0)
    status = ("configuration-error" if configuration_error else
              "partial-failure" if failed and successful else "failure" if failed else
              "dry-run" if dry_run else "success")

    task_details = {name: dict.fromkeys(OUTCOME_LABELS, 0) for name in TASK_NAMES}
    business_results = {name: [] for name in TASK_NAMES}
    for index, outcomes in enumerate(account_outcomes, 1):
        for name, (result, message) in outcomes.items():
            task_details[name][result] += 1
            business_results[name].append({"account": index, "status": result, "message": redact(message)})

    lines = [f"{TITLE}，状态 {status}，模式 {mode}",
             f"账号总数 {len(results)}，成功 {successful}，失败 {failed}，预演通过 {validated}"]
    if config_message:
        lines.append(f"配置错误 {config_message}")
    for name, counts in task_details.items():
        count_text = "，".join(f"{label} {counts[key]}" for key, label in OUTCOME_LABELS.items())
        lines.append(f"{name}：{count_text}")
        lines.extend(f"账号 {item['account']} {OUTCOME_LABELS[item['status']]}，{item['message']}"
                     for item in business_results[name])
    body = "\n".join(redact(line) for line in lines)

    notification = "未启用或未选中"
    email = "全局关闭或未选中"
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    if dry_run:
        notification = "离线预演，仅生成通知摘要"
        email = "离线预演"
    else:
        notify_mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
        selected = False
        if notify_mode in TRUE or notify_mode == "auto":
            try:
                selected = notify_selected()
            except (OSError, RuntimeError):
                notification = "通知不可用"
        selection_allows = "QINGLONG_NOTIFY_SCRIPTS" not in os.environ or selected
        if selection_allows and (notify_mode in TRUE or notify_mode == "auto"):
            if selected or notify_mode in TRUE:
                try:
                    notification = qinglong_notify((body + "\n" + _ql_run_footer))
                except (Exception, SystemExit):
                    notification = "通知不可用"
            email = email_notify((body + "\n" + _ql_run_footer))
    elapsed = round(time.monotonic() - started, 3)
    finished = datetime.now().isoformat(timespec="seconds")
    log("----------------------------------------")
    log(f"任务统计 账号总数 {len(results)}，成功 {successful}，失败 {failed}，预演通过 {validated}")
    totals = {key: sum(item[key] for item in results) for key in ("total", "success", "alreadyComplete", "skipped", "failed")}
    log(f"子任务统计 总数 {totals['total']}，成功 {totals['success']}，已完成 {totals['alreadyComplete']}，跳过 {totals['skipped']}，失败 {totals['failed']}")
    log(f"通知状态 {notification} | 邮箱通知 {email}")
    log(f"完成时间 {finished} | 总耗时 {elapsed} 秒 | 最终状态 {status}")
    summary = {"task": TITLE, "mode": "dry-run" if dry_run else "live", "status": status,
               "accounts": len(results), "successfulAccounts": successful, "failedAccounts": failed,
               "validatedAccounts": validated, "configurationError": configuration_error,
               "tasks": totals, "accountResults": results, "task_details": task_details,
               "business_results": business_results, "configurationMessage": config_message,
               "notification": notification, "emailNotification": email, "startTime": start_time,
               "finishTime": finished, "elapsedSeconds": elapsed, "exitCode": exit_code}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(run())
