#!/usr/bin/env python3
# name: AcFun每日任务
# cron: 9 0 * * *
# filename: acfun.py
# qinglong-notification-tasks: 登录验证,签到,等级和香蕉余额查询,点赞,点赞后取消,发布弹幕,投一根香蕉,分享任务上报
# DAILY_ACCOUNTS 中旧 ACFUN 行随此任务执行，原账号选项和专用账号分开。
# Sitoi/dailycheckin @ 135cc236e59ac4f14bcddc44acb3cbb3ed6010b5
# BeacherZ/dailycheckin-plus @ 8d3078bd1418fb6cef268cb9ccc5b8389dffcf86
# MIT License
# Copyright (c) 2021 Sitoi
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
"""兼容原手机号|密码、网页 Cookie 与旧 Cookie 变量的独立青龙任务。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
import datetime
import fnmatch
import http.cookiejar
import importlib
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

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


TITLE = "AcFun每日任务"
CATALOG_ID = "0f0989a0ef3d7803"
WEB = "https://www.acfun.cn"
IDENTITY = "https://id.app.acfun.cn"
INTERACTION = "https://kuaishouzt.com"
APP = "https://api-ipv6.acfunchina.com"
ALLOWED_ORIGINS = {WEB, IDENTITY, INTERACTION, APP}
WEB_HOSTS = ("www.acfun.cn", "id.app.acfun.cn")
COOKIE_FIELDS = ("acPasstoken", "auth_key")
SHARE_PATH = "/rest/app/task/reportTaskAction?taskType=1&market=tencent&product=ACFUN_APP&appMode=0"
TIMEOUT = 15
MAX_RESPONSE = 2 * 1024 * 1024
TRUE = {"1", "true", "yes", "on"}
FALSE = {"0", "false", "no", "off"}
CAPTCHA_FAILURE = "官方要求安全验证或限制请求，请在 AcFun 官方客户端处理后重新运行"
LABELS = {
    "auth": "登录验证",
    "sign": "签到",
    "info": "等级和香蕉余额查询",
    "like": "点赞",
    "like-cycle": "点赞后取消",
    "danmu": "发布弹幕",
    "banana": "投一根香蕉",
    "share": "分享任务上报",
}
VIDEO_ACTIONS = {"like", "like-cycle", "danmu", "banana"}
RESULTS = ("success", "already_complete", "skipped", "failed")
RESULT_NAMES = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
LEGACY_NOTIFY_IDENTITIES = (
    CATALOG_ID,
    "acfun",
    "acfun.py",
    "scripts/acfun.py",
    "2ecd586638b72a85",
    "beacherz_dailycheckin_plus_acfun",
    "beacherz_dailycheckin_plus_acfun.py",
    "scripts/beacherz_dailycheckin_plus_acfun.py",
)


class TaskError(Exception):
    """可以输出的脱敏错误。"""


class AuthChallenge(TaskError):
    """需要停止请求并转到官方客户端处理的鉴权挑战。"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError("接口跳转已拒绝，请在 AcFun 官方客户端核对登录状态")


@dataclass
class Account:
    mode: str
    phone: str = ""
    password: str = ""
    cookies: dict = None
    migrated: bool = False
    text: str = ""

    def exact_key(self):
        if self.mode == "phone":
            return self.mode, self.phone, self.password
        if all(name in self.cookies for name in COOKIE_FIELDS):
            return self.mode, *(self.cookies[name] for name in COOKIE_FIELDS)
        return self.mode, tuple(sorted(self.cookies.items()))

    def secrets(self):
        if self.mode == "phone":
            return self.phone, self.password
        return tuple(value for value in self.cookies.values() if len(value) >= 4)


def log(message):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


def rows_from_env():
    phone = os.getenv("ACFUN_ACCOUNTS", "")
    cookies = [os.getenv(name, "") for name in ("ACFUN_COOKIE", "ACFUN_COOKIES")]
    return [(mode, line) for mode, text in (("phone", phone), ("cookie", "\n".join(cookies)))
            for line in text.splitlines() if line.strip()]


def valid_cookie_value(value):
    return isinstance(value, str) and bool(value) and re.fullmatch(r"[!-~]+", value) and ";" not in value


def parse_account(mode, line, migrated=False):
    if not line.isprintable():
        raise TaskError("账号参数含有无效字符")
    if mode == "phone":
        phone, separator, password = line.partition("|")
        if not separator or not phone.strip() or not password:
            raise TaskError("手机号账号需为 手机号|密码")
        return Account(mode, phone.strip(), password, migrated=migrated)
    pairs = {}
    for item in line.split(";"):
        name, separator, value = item.strip().partition("=")
        if not separator:
            continue
        name, value = name.strip(), value.strip()
        if (migrated or name in COOKIE_FIELDS) and name in pairs and pairs[name] != value:
            raise TaskError("网页 Cookie 含有冲突的登录字段")
        if re.fullmatch(r"[A-Za-z0-9_!#$%&'*+.^`|~-]+", name) and valid_cookie_value(value):
            pairs[name] = value
    if not pairs or (not migrated and not all(pairs.get(name) for name in COOKIE_FIELDS)):
        raise TaskError("网页 Cookie 登录字段不完整，请从官方站点更新本人会话")
    return Account(mode, cookies=pairs, migrated=migrated)


def challenge(data):
    if not isinstance(data, dict):
        return False
    indicators = ("needCaptcha", "needVerify", "captcha", "captchaUrl", "verifyUrl", "challenge")
    if any(data.get(field) not in (None, False, "", "0", "false", [], {}) for field in indicators):
        return True
    message = " ".join(str(data.get(field, "")) for field in ("msg", "message")).casefold()
    return any(word in message for word in ("验证码", "安全验证", "人机验证", "captcha", "security verification"))


def successful(data, code=0):
    if challenge(data):
        raise AuthChallenge(CAPTCHA_FAILURE)
    if not isinstance(data, dict) or type(data.get("result")) is not int or data["result"] != code:
        raise TaskError("AcFun 未返回明确业务成功结果")
    return data


def frontend_request(opener, url, data=None, method="GET", headers=None, limit=MAX_RESPONSE):
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.geturl() != url:
                raise TaskError("接口跳转已拒绝")
            if not 200 <= response.status < 300:
                raise TaskError("AcFun 返回非成功 HTTP 状态")
            raw = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code in {401, 403, 429}:
            raise AuthChallenge(CAPTCHA_FAILURE) from None
        raise TaskError("AcFun 返回非成功 HTTP 状态") from None
    except (OSError, ValueError):
        raise TaskError("网络超时或请求失败") from None
    if len(raw) > limit:
        raise TaskError("接口响应过大")
    return raw


class Client:
    def __init__(self, account):
        self.account = account
        policy = http.cookiejar.DefaultCookiePolicy(
            strict_ns_domain=http.cookiejar.DefaultCookiePolicy.DomainStrictNonDomain
        )
        self.jar = http.cookiejar.CookieJar(policy)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.profile = None
        self.interaction_token = None
        if account.mode == "cookie":
            for host in WEB_HOSTS:
                for name, value in account.cookies.items():
                    self.jar.set_cookie(http.cookiejar.Cookie(
                        0, name, value, None, False, host, False, False, "/", True,
                        True, None, True, None, None, {}, False,
                    ))

    def request(self, origin, path, *, fields=None, method="GET", raw=False, share_credentials=None):
        # 路径由本模块固定业务入口定义，外部响应无法改变站点或请求目标。
        if origin not in ALLOWED_ORIGINS or not path.startswith("/") or path.startswith("//"):
            raise TaskError("接口超出 AcFun 已审站点")
        if share_credentials is not None and (origin != APP or path != SHARE_PATH):
            raise TaskError("分享凭据只能用于对应的 AcFun 分享入口")
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
        if origin in (WEB, IDENTITY):
            headers["Referer"] = WEB + "/"
        if share_credentials:
            headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in share_credentials.items())
        body = None
        if fields is not None:
            body = urllib.parse.urlencode(fields).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
        raw_bytes = frontend_request(self.opener, origin + path, body, method, headers)
        try:
            text = raw_bytes.decode("utf-8")
            if raw:
                title = re.search(r"<title[^>]*>([^<]*)</title>", text, re.I)
                if title and any(word in title[1] for word in ("验证码", "人机验证", "安全验证")):
                    raise AuthChallenge(CAPTCHA_FAILURE)
                return text
            return json.loads(text)
        except (UnicodeError, ValueError):
            raise TaskError("响应无法核验；如页面要求验证，请在 AcFun 官方客户端处理") from None

    def login(self, app=False):
        path = "/rest/app/login/signin" if app else "/rest/web/login/signin"
        fields = {"username": self.account.phone, "password": self.account.password}
        if not app:
            # Preserve the ordinary web login form. Verification responses end this attempt.
            fields.update(key="", captcha="")
        data = self.request(IDENTITY, path, fields=fields, method="POST")
        if not isinstance(data, dict) or type(data.get("result")) is not int or data["result"] != 0:
            if challenge(data):
                raise AuthChallenge(CAPTCHA_FAILURE)
            raise TaskError("登录未确认；如遇验证码，请先在 AcFun 官方客户端完成验证")
        return successful(data)

    def read_profile(self):
        result = successful(self.request(WEB, "/rest/pc-direct/user/personalInfo"))
        info = result.get("info")
        if not isinstance(info, dict) or not info:
            raise TaskError("网页会话已失效或官方账户信息缺失")
        self.profile = info
        return info

    def authenticate(self, identify):
        login = self.login() if self.account.mode == "phone" else None
        return self.read_profile() if identify or login is None else login

    def video(self):
        data = successful(self.request(WEB, "/rest/pc-direct/rank/channel"))
        ranks = data.get("rankList")
        first = ranks[0] if isinstance(ranks, list) and ranks else None
        content = str(first.get("contentId", "")) if isinstance(first, dict) else ""
        if not re.fullmatch(r"[0-9]+", content):
            raise TaskError("排行榜没有可核验的视频")
        return content

    def like(self, action, content):
        if self.interaction_token is None:
            token = successful(self.request(
                IDENTITY, "/rest/web/token/get?sid=acfun.midground.api", method="POST",
            )).get("acfun.midground.api_st")
            if not valid_cookie_value(token):
                raise TaskError("AcFun 未返回有效的点赞授权")
            self.interaction_token = token
        fields = {
            "kpn": "ACFUN_APP", "kpf": "PC_WEB", "subBiz": "mainApp", "interactType": "1",
            "objectType": "2", "objectId": content, "acfun.midground.api_st": self.interaction_token,
        }
        successful(self.request(INTERACTION, "/rest/zt/interact/add", fields=fields, method="POST"), 1)
        if action == "like-cycle":
            log("点赞已确认，开始执行已选的取消点赞")
            successful(self.request(INTERACTION, "/rest/zt/interact/delete", fields=fields, method="POST"), 1)

    def danmu(self, content):
        page = self.request(WEB, "/v/ac" + content, raw=True)
        video = re.search(r'"currentVideoId"\s*:\s*(\d+)', page)
        channel = re.search(r'\{subChannelId:(\d+),subChannelName:"([^"\r\n]+)"\}', page)
        if not video or not channel:
            raise TaskError("未获取可核验的视频或分区，弹幕未提交")
        successful(self.request(WEB, "/rest/pc-direct/new-danmaku/add", fields={
            "mode": "1", "color": "16777215", "size": "25",
            "body": public_text(self.account.text) if self.account.text else public_text(),
            "videoId": video[1], "position": "2719", "type": "douga", "id": content,
            "subChannelId": channel[1], "subChannelName": channel[2],
        }, method="POST"))

    def share(self):
        if self.account.mode == "phone":
            data = self.login(app=True)
            cookie = {"acPasstoken": data.get("acPassToken"), "auth_key": data.get("auth_key")}
        else:
            cookie = {name: self.account.cookies[name] for name in COOKIE_FIELDS}
        if type(cookie["auth_key"]) is int:
            cookie["auth_key"] = str(cookie["auth_key"])
        if not all(valid_cookie_value(value) for value in cookie.values()):
            raise TaskError("AcFun 未提供本次分享所需的账号授权")
        successful(self.request(APP, SHARE_PATH, share_credentials=cookie))

    def action(self, action, content):
        if action == "sign":
            result = self.request(WEB, "/rest/pc-direct/user/signIn", method="POST")
            if self.account.migrated and isinstance(result, dict) and type(result.get("result")) is int and result["result"] == 122:
                successful(result, 122)
                self.profile = None
                return "already_complete", "官方确认今日已签到"
            result = successful(result)
            msg = result.get("msg") or result.get("message") or ""
            if isinstance(msg, str) and any(x in msg for x in ("已签到", "签过到", "签到过")):
                return "already_complete", "官方确认今日已签到"
            if self.account.mode == "phone" or self.account.migrated:
                self.profile = None
        elif action == "info":
            profile = self.profile or self.read_profile()
            values = {key: profile.get(key) for key in ("level", "banana")}
            if any(type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in values.values()):
                raise TaskError("账户等级或香蕉余额缺失或无效")
            return "success", f"等级 {values['level']}，香蕉余额 {values['banana']}"
        elif action in ("like", "like-cycle"):
            self.like(action, content)
        elif action == "banana":
            successful(self.request(WEB, "/rest/pc-direct/banana/throwBanana", fields={
                "resourceId": content, "count": "1", "resourceType": "2",
            }, method="POST"))
            if self.account.mode == "phone":
                self.profile = None
        elif action == "danmu":
            self.danmu(content)
        elif action == "share":
            self.share()
        return "success", "AcFun 已确认结果"


def account_id(profile):
    ids = set()
    for key in ("userId", "uid"):
        value = profile.get(key)
        if type(value) in (int, str) and re.fullmatch(r"[0-9]{1,24}", str(value)) and int(value):
            ids.add(int(value))
    return next(iter(ids)) if len(ids) == 1 else None


def show_identity(profile, account):
    for key in ("nickname", "nickName", "userName", "username", "displayName", "userId", "uid"):
        value = profile.get(key)
        if type(value) not in (str, int):
            continue
        text = str(value)
        if (text.strip() and text.isprintable() and len(text) <= 120
                and not re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text)
                and not any(secret in text for secret in account.secrets())):
            log(f"账号身份（{key}）：{json.dumps(text, ensure_ascii=False)}")
            return


def normalize(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def fallback_text():
    return normalize(os.getenv("ACFUN_LOCAL_TEXT", "今天也要保持好心情。"))


def public_text(migrated_fallback=""):
    text, error = random_text([migrated_fallback or fallback_text()])
    if error:
        log("文案提供方不可用或内容未通过校验，使用本地备用文案")
    return text


def notify_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in TRUE:
        return True
    if switch in FALSE or switch not in {"", "auto"}:
        return False
    selectors = re.split(r"[,;\s]+", os.getenv("QINGLONG_NOTIFY_SCRIPTS", "").strip().lower())
    return any(fnmatch.fnmatchcase(identity, selector)
               for selector in selectors if selector for identity in LEGACY_NOTIFY_IDENTITIES)


def panel_sender():
    for api in (globals().get("QLAPI"), getattr(builtins, "QLAPI", None)):
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            return sender
    try:
        api = importlib.import_module("QLAPI")
    except ImportError:
        return None
    sender = getattr(api, "systemNotify", None)
    return sender if callable(sender) else None


def call_sender(sender, body):
    with open(os.devnull, "w", encoding="utf-8") as muted, redirect_stdout(muted), redirect_stderr(muted):
        result = sender(TITLE, body)
        if inspect.isawaitable(result):
            result = asyncio.run(result)
    return "通知发送未确认" if result is False else "已发送"


def notify(body, dry_run):
    names = ("DAILY_ACCOUNTS", "DAILY_OPTIONS", "DAILY_LOCAL_TEXT", "ACFUN_ACCOUNTS", "ACFUN_COOKIE", "ACFUN_COOKIES")
    protected = {name: os.environ.pop(name) for name in names if name in os.environ}
    try:
        return send_notification(body, dry_run)
    finally:
        os.environ.update(protected)


def send_notification(body, dry_run):
    if not notify_enabled():
        return "已关闭"
    if dry_run:
        return "断网预演，已生成通知摘要"
    try:
        system_notify = panel_sender()
        if system_notify:
            return call_sender(system_notify, body)
        try:
            sender = importlib.import_module("notify").send
        except (ImportError, AttributeError):
            dirs = [Path("/ql/data/scripts"), Path("/ql/scripts")]
            if os.getenv("QINGLONG_NOTIFY_DIR"):
                dirs.insert(0, Path(os.environ["QINGLONG_NOTIFY_DIR"]))
            path = next((folder / "notify.py" for folder in dirs if (folder / "notify.py").is_file()), None)
            if path:
                spec = importlib.util.spec_from_file_location("acfun_ql_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = module.send
            else:
                js = next((folder / "sendNotify.js" for folder in dirs if (folder / "sendNotify.js").is_file()), None)
                if js is None:
                    return "通知模块不可用"
                runner = (
                    "const m=require(process.argv[1]); Promise.resolve((m.sendNotify||m)"
                    "(process.argv[2],process.argv[3])).catch(()=>process.exit(1));"
                )
                env = {key: value for key, value in os.environ.items() if not key.startswith("ACFUN_")}
                subprocess.run(["node", "-e", runner, str(js.resolve()), TITLE, body],
                               env=env, timeout=15, check=True, capture_output=True)
                return "已发送"
        return call_sender(sender, body)
    except (Exception, SystemExit):
        return "通知不可用或发送失败"


@dataclass
class AccountRun:
    attempted: set
    challenged: bool = False


def counts_lines(counts):
    return [f"📋 总数 {sum(counts.values())}",
            *(f"{ICONS[result]} {RESULT_NAMES[result]} {counts.get(result, 0)}" for result in RESULTS)]


def run_account(index, mode, line, tasks, dry, identify, seen_exact, seen_uids, *, migrated=False, text=""):
    outcomes = {}
    details = []
    started = time.monotonic()
    planned = len(tasks) + 1

    def begin(action):
        log(f"账号 {index} · 阶段 {len(outcomes) + 1}/{planned} {LABELS[action]} · 开始")
        return time.monotonic()

    def record(action, result, message, stage_started):
        outcomes[action] = result
        count = len(outcomes)
        log(f"账号 {index} · 阶段 {count}/{planned} {LABELS[action]} · "
            f"{ICONS[result]} {RESULT_NAMES[result]}，{message} · 耗时 {time.monotonic() - stage_started:.2f} 秒")
        log(f"📊 账号 {index} · 进度 {count}/{planned} ({100 * count / planned:.1f}%)")

    client = None
    state = AccountRun(set())
    action_keys = {"like" if action == "like-cycle" else action for action in tasks}
    duplicate = False
    auth_started = begin("auth")
    try:
        account = parse_account(mode, line, migrated=True) if migrated else parse_account(mode, line)
        account.text = text
        key = account.exact_key()
        if not dry:
            state = seen_exact.get(key, state)
            duplicate = state.challenged or action_keys <= state.attempted
            if not duplicate:
                client = Client(account)
                profile = client.authenticate(identify)
                uid = account_id(profile)
                if identify and uid is None and any(action != "info" for action in tasks):
                    raise TaskError("多账号配置的去重需要 AcFun 返回明确帐号标识，本账号未提交动作")
                if uid is not None:
                    state = seen_uids.setdefault(uid, state)
                seen_exact[key] = state
                duplicate = state.challenged or action_keys <= state.attempted
                if not duplicate:
                    show_identity(profile, account)
        if duplicate:
            record("auth", "skipped", "同账号业务已处理或暂停", auth_started)
        else:
            record("auth", "skipped" if dry else "success",
                   "配置格式通过，预演未验证登录" if dry else "已验证官方登录状态", auth_started)
    except AuthChallenge as exc:
        state.challenged = True
        seen_exact[key] = state
        record("auth", "failed", str(exc), auth_started)
    except TaskError as exc:
        record("auth", "failed", str(exc), auth_started)
    except Exception:
        record("auth", "failed", "账号验证未完成", auth_started)

    content = None
    for action in tasks:
        stage_started = begin(action)
        action_key = "like" if action == "like-cycle" else action
        if duplicate or action_key in state.attempted:
            record(action, "skipped", "同账号动作已处理或暂停", stage_started)
            continue
        if outcomes["auth"] == "failed" or state.challenged or dry or (migrated and "failed" in outcomes.values()):
            reason = "断网预演，未执行业务" if dry and outcomes["auth"] != "failed" else "账号或安全前置条件未通过"
            record(action, "skipped", reason, stage_started)
            continue
        try:
            if content is None and action in VIDEO_ACTIONS:
                content = client.video()
            state.attempted.add(action_key)
            result, message = client.action(action, content)
            record(action, result, message, stage_started)
            if action in ("sign", "info"):
                details.append(f"{LABELS[action]} {message}")
        except AuthChallenge as exc:
            state.challenged = True
            record(action, "failed", str(exc), stage_started)
        except TaskError as exc:
            record(action, "failed", str(exc), stage_started)
        except Exception:
            record(action, "failed", "业务结果未确认", stage_started)
    counts = {result: list(outcomes.values()).count(result) for result in RESULTS}
    log(f"📊 账号 {index} 签到统计汇总")
    for line in counts_lines(counts):
        log(line)
    log(f"==== 账号 {index} 签到结束 · 耗时 {time.monotonic() - started:.2f} 秒 ====")
    return outcomes, details


def migration_rows():
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        task, divider, raw = line.strip().partition("|")
        if divider and task.strip().upper() == "ACFUN":
            yield raw.strip()


def migrated_plan(raw):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise TaskError("聚合选项必须是对象")
    settings = options.get("ACFUN")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise TaskError("聚合选项不得包含账号凭据")
    original = json.loads(raw) if raw.startswith("{") else {"cookie": raw}
    if not isinstance(original, dict):
        raise TaskError("聚合账号必须是 Cookie 或 JSON 对象")
    config = {**settings, **original}
    if config.get("proxy") not in (None, False, ""):
        raise TaskError("AcFun 聚合账号不支持代理")
    cookie = config.get("cookie")
    phone, password = config.get("phone"), config.get("password")
    if isinstance(cookie, str) and cookie.strip():
        mode, row = "cookie", cookie.strip()
    elif type(phone) in (str, int) and str(phone).strip() and isinstance(password, str) and password:
        mode, row = "phone", f"{phone}|{password}"
    else:
        raise TaskError("AcFun 聚合账号缺少 Cookie 或手机号和密码")
    tasks = ["sign", "info"]
    if config.get("like") in (True, 1, "1", "true", "是"):
        tasks.append("like-cycle")
    raw_text = config.get("danmu_text")
    if raw_text not in (None, False, "") and not isinstance(raw_text, str):
        raise TaskError("弹幕文本必须为字符串")
    text = ""
    if isinstance(raw_text, str) and raw_text:
        tasks.append("danmu")
        text = normalize(os.getenv("DAILY_LOCAL_TEXT") or raw_text)
        if not 1 <= len(text) <= 280:
            text = "记录生活，珍惜今天。"
    if config.get("banana") in (True, 1, "1", "true", "是"):
        tasks.append("banana")
    return mode, row, tasks, text


def main():
    started = time.monotonic()
    dry_flag = os.getenv("ACFUN_DRY_RUN", "0").strip().lower()
    global_dry = dry_flag in TRUE
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    source = os.getenv("ACFUN_ACCOUNT_SOURCE", "all").strip().lower()
    dedicated = rows_from_env() if source in {"all", "dedicated"} else []
    migrations = list(migration_rows()) if source in {"all", "migrated"} else []
    dry = global_dry or (daily_dry and bool(migrations) and not dedicated)
    mode = "dry-run" if dry else "live"
    rows = [(kind, row, False) for kind, row in dedicated] + [("", row, True) for row in migrations]
    tasks = [name.strip() for name in os.getenv("ACFUN_TASKS", "sign,info").split(",") if name.strip()]
    invalid_dedicated_tasks = (not tasks
        or bool(set(tasks) - (LABELS.keys() - {"auth"}))
        or len(tasks) != len(set(tasks)) or {"like", "like-cycle"} <= set(tasks)
        or ("danmu" in tasks and not 1 <= len(fallback_text()) <= 280))
    config_error = (source not in {"all", "dedicated", "migrated"} or dry_flag not in TRUE | FALSE
                    or not rows or (not migrations and invalid_dedicated_tasks))
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，模式 {mode}，账号配置 {len(rows)} 行")
    task_details = {label: dict.fromkeys(RESULTS, 0) for label in LABELS.values()}
    seen_exact, seen_uids = {}, {}
    verified = failed = duplicates = 0
    useful = []
    if config_error:
        failed = len(rows) or 1
        log("配置错误：请核对账号、账号来源、任务、预演开关或弹幕备用文案")
    else:
        identify = len(rows) > 1
        for index, (kind, row, migrated) in enumerate(rows, 1):
            account_started = time.monotonic()
            log(f"==== 账号 {index}/{len(rows)} 开始 ====")
            account_dry = global_dry or (migrated and daily_dry)
            account_tasks, text = tasks, ""
            if migrated:
                try:
                    kind, row, account_tasks, text = migrated_plan(row)
                except (TaskError, ValueError, RecursionError):
                    log(f"❌ 账号 {index} 阶段 1/1 配置失败：旧聚合凭据或选项无效；耗时 {time.monotonic() - account_started:.2f} 秒")
                    task_details[LABELS["auth"]]["failed"] += 1
                    failed += 1
                    useful.append(f"账号 {index}：配置失败，未执行任务")
                    continue
            elif invalid_dedicated_tasks:
                log(f"❌ 账号 {index} 阶段 1/1 配置失败：专用任务选项无效；耗时 {time.monotonic() - account_started:.2f} 秒")
                task_details[LABELS["auth"]]["failed"] += 1
                failed += 1
                useful.append(f"账号 {index}：配置失败，未执行任务")
                continue
            outcomes, details = run_account(index, kind, row, account_tasks, account_dry,
                                            identify, seen_exact, seen_uids, migrated=migrated, text=text)
            for action, result in outcomes.items():
                task_details[LABELS[action]][result] += 1
            if "failed" in outcomes.values():
                failed += 1
            elif all(outcomes[action] == "skipped" for action in outcomes) and not account_dry:
                duplicates += 1
            elif not account_dry:
                verified += 1
            counts_text = "，".join(f"{RESULT_NAMES[name]} {list(outcomes.values()).count(name)}" for name in RESULTS)
            useful.append(f"账号 {index}：共 {len(outcomes)} 项，{counts_text}，耗时 {time.monotonic() - account_started:.2f} 秒"
                          + ("；" + "，".join(details) if details else ""))
    if config_error:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if verified else "failure"
    else:
        status = "dry-run" if dry else "success"
    code = int(bool(failed))
    if dry and not code:
        log("DRY_RUN_OK：配置和动作计划通过，未发送任何请求")
    totals = {key: sum(detail[key] for detail in task_details.values()) for key in RESULTS}
    steps = {"total": sum(totals.values()), "success": totals["success"],
             "alreadyComplete": totals["already_complete"], "skipped": totals["skipped"],
             "failed": totals["failed"]}
    counts = f"账号配置 {len(rows)} 行，成功 {verified}，重复 {duplicates}，失败 {failed}，状态 {status}"
    task_lines = [label + "：" + "，".join(f"{RESULT_NAMES[k]} {n}" for k, n in detail.items())
                  for label, detail in task_details.items() if any(detail.values())]
    completed = f"任务总计 {steps['total']} 项 · 业务耗时 {time.monotonic() - started:.2f} 秒"
    body = "\n".join([counts, completed, *counts_lines(totals), *task_lines, *useful])
    footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry or dry_flag not in TRUE | FALSE)
    log(body)
    log(f"任务统计 {steps}，通知 {notification}，完成时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，"
        f"总耗时 {time.monotonic() - started:.2f} 秒，最终状态 {status}")
    print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "catalogId": CATALOG_ID, "mode": mode, "accounts": len(rows),
        "success": verified, "failed": failed, "duplicateAccounts": duplicates, "steps": steps,
        "task_details": task_details, "status": status, "notification": notification, "exitCode": code,
    }, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return code


if __name__ == "__main__":
    sys.exit(main())
