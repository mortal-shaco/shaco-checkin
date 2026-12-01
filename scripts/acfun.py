#!/usr/bin/env python3
# name: AcFun每日任务
# cron: 9 0 * * *
# filename: acfun.py
# qinglong-notification-tasks: 登录验证,签到,等级和香蕉余额查询,点赞,点赞后取消,发布弹幕,投一根香蕉,分享任务上报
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

TITLE = "AcFun每日任务"
CATALOG_ID = "0f0989a0ef3d7803"
WEB = "https://www.acfun.cn"
IDENTITY = "https://id.app.acfun.cn"
INTERACTION = "https://kuaishouzt.com"
APP = "https://api-ipv6.acfunchina.com"
TEXT_URL = "https://v1.hitokoto.cn/?encode=json"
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

    def exact_key(self):
        if self.mode == "phone":
            return self.mode, self.phone, self.password
        return self.mode, *(self.cookies[name] for name in COOKIE_FIELDS)

    def secrets(self):
        if self.mode == "phone":
            return self.phone, self.password
        return tuple(self.cookies[name] for name in COOKIE_FIELDS)


def log(message):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


def rows_from_env():
    phone = os.getenv("ACFUN_ACCOUNTS", "")
    cookie = os.getenv("ACFUN_COOKIE", "")
    if not cookie.strip():
        cookie = os.getenv("ACFUN_COOKIES", "")
    return [(mode, line) for mode, text in (("phone", phone), ("cookie", cookie))
            for line in text.splitlines() if line.strip()]


def valid_cookie_value(value):
    return isinstance(value, str) and bool(value) and re.fullmatch(r"[!-~]+", value) and ";" not in value


def parse_account(mode, line):
    if not line.isprintable():
        raise TaskError("账号参数含有无效字符")
    if mode == "phone":
        phone, separator, password = line.partition("|")
        if not separator or not phone.strip() or not password:
            raise TaskError("手机号账号需为 手机号|密码")
        return Account(mode, phone.strip(), password)
    pairs = {}
    for item in line.split(";"):
        name, separator, value = item.strip().partition("=")
        if not separator:
            continue
        name, value = name.strip(), value.strip()
        if name in COOKIE_FIELDS and name in pairs and pairs[name] != value:
            raise TaskError("网页 Cookie 含有冲突的登录字段")
        if re.fullmatch(r"[A-Za-z0-9_!#$%&'*+.^`|~-]+", name) and valid_cookie_value(value):
            pairs[name] = value
    if not all(pairs.get(name) for name in COOKIE_FIELDS):
        raise TaskError("网页 Cookie 登录字段不完整，请从官方站点更新本人会话")
    return Account(mode, cookies=pairs)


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
            "mode": "1", "color": "16777215", "size": "25", "body": public_text(),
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
            result = successful(self.request(WEB, "/rest/pc-direct/user/signIn", method="POST"))
            msg = result.get("msg") or result.get("message") or ""
            if isinstance(msg, str) and any(x in msg for x in ("已签到", "签过到", "签到过")):
                return "already_complete", "官方确认今日已签到"
            if self.account.mode == "phone":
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


def public_text():
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        data = json.loads(frontend_request(opener, TEXT_URL, headers={"Accept": "application/json"}, limit=16384))
        text = normalize(data.get("hitokoto"))
        author, source = (normalize(data.get(k)) for k in ("from_who", "from"))
        if not text:
            raise ValueError()
        if author and source:
            text += f" —— {author}《{source}》"
        elif source:
            text += f" ——《{source}》"
        elif author:
            text += f" —— {author}"
        if len(text) <= 280:
            return text
    except (TaskError, ValueError, AttributeError):
        pass
    log("文案提供方不可用或内容未通过校验，使用本地备用文案")
    return fallback_text()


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


def run_account(index, mode, line, tasks, dry, identify, seen_exact, seen_uids):
    outcomes = {}
    details = []
    started = time.monotonic()

    def record(action, result, message, stage_started):
        outcomes[action] = result
        log(f"账号 {index} 阶段 {len(outcomes)}/{len(tasks) + 1} {LABELS[action]}："
            f"{result}，{message}；耗时 {time.monotonic() - stage_started:.2f} 秒")

    client = None
    duplicate = False
    try:
        account = parse_account(mode, line)
        key = account.exact_key()
        duplicate = key in seen_exact
        seen_exact.add(key)
        if not duplicate and not dry:
            client = Client(account)
            profile = client.authenticate(identify)
            uid = account_id(profile)
            if identify and uid is None and any(action != "info" for action in tasks):
                raise TaskError("多账号配置的去重需要 AcFun 返回明确帐号标识，本账号未提交动作")
            duplicate = uid is not None and uid in seen_uids
            if uid is not None:
                seen_uids.add(uid)
            if not duplicate:
                show_identity(profile, account)
        if duplicate:
            record("auth", "skipped", "同一账号已处理，不重复执行", started)
        else:
            record("auth", "skipped" if dry else "success",
                   "配置格式通过，预演未验证登录" if dry else "已验证官方登录状态", started)
    except TaskError as exc:
        record("auth", "failed", str(exc), started)
    except Exception:
        record("auth", "failed", "账号验证未完成", started)

    content = None
    challenged = False
    for action in tasks:
        stage_started = time.monotonic()
        if duplicate or outcomes["auth"] == "failed" or challenged or dry:
            reason = "断网预演，未执行业务" if dry and outcomes["auth"] != "failed" else "账号或安全前置条件未通过"
            if duplicate:
                reason = "同一账号动作已由现有会话安排"
            record(action, "skipped", reason, stage_started)
            continue
        try:
            if content is None and action in VIDEO_ACTIONS:
                content = client.video()
            result, message = client.action(action, content)
            record(action, result, message, stage_started)
            if action in ("sign", "info"):
                details.append(f"{LABELS[action]} {message}")
        except AuthChallenge as exc:
            challenged = True
            record(action, "failed", str(exc), stage_started)
        except TaskError as exc:
            record(action, "failed", str(exc), stage_started)
        except Exception:
            record(action, "failed", "业务结果未确认", stage_started)
    counts = {name: list(outcomes.values()).count(name) for name in RESULTS}
    log(f"账号 {index} 统计：{counts}；耗时 {time.monotonic() - started:.2f} 秒")
    return outcomes, details


def main():
    started = time.monotonic()
    dry_flag = os.getenv("ACFUN_DRY_RUN", "0").strip().lower()
    dry = dry_flag in TRUE
    mode = "dry-run" if dry else "live"
    rows = rows_from_env()
    tasks = [name.strip() for name in os.getenv("ACFUN_TASKS", "sign,info").split(",") if name.strip()]
    config_error = (
        dry_flag not in TRUE | FALSE or not rows or not tasks
        or bool(set(tasks) - (LABELS.keys() - {"auth"}))
        or len(tasks) != len(set(tasks)) or {"like", "like-cycle"} <= set(tasks)
        or ("danmu" in tasks and not 1 <= len(fallback_text()) <= 280)
    )
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，模式 {mode}，账号配置 {len(rows)} 行")
    task_details = {label: dict.fromkeys(RESULTS, 0) for label in LABELS.values()}
    seen_exact, seen_uids = set(), set()
    verified = failed = duplicates = 0
    useful = []
    if config_error:
        failed = len(rows) or 1
        log("配置错误：请核对账号、任务、预演开关或弹幕备用文案")
    else:
        identify = len(rows) > 1
        for index, (kind, row) in enumerate(rows, 1):
            log(f"账号 {index} 开始")
            outcomes, details = run_account(index, kind, row, tasks, dry, identify, seen_exact, seen_uids)
            for action, result in outcomes.items():
                task_details[LABELS[action]][result] += 1
            if "failed" in outcomes.values():
                failed += 1
            elif all(outcomes[action] == "skipped" for action in outcomes) and not dry:
                duplicates += 1
            elif not dry:
                verified += 1
            if details:
                useful.append(f"账号 {index}：" + "，".join(details))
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
    task_lines = [label + "：" + "，".join(f"{k} {n}" for k, n in detail.items())
                  for label, detail in task_details.items() if any(detail.values())]
    body = "\n".join([counts, *task_lines, *useful])
    notification = notify(body, dry or dry_flag not in TRUE | FALSE)
    log(body)
    log(f"任务统计 {steps}，通知 {notification}，完成时间 {datetime.datetime.now():%Y-%m-%d %H:%M:%S}，"
        f"总耗时 {time.monotonic() - started:.2f} 秒，最终状态 {status}")
    print("TASK_SUMMARY=" + json.dumps({
        "task": TITLE, "catalogId": CATALOG_ID, "mode": mode, "accounts": len(rows),
        "success": verified, "failed": failed, "duplicateAccounts": duplicates, "steps": steps,
        "task_details": task_details, "status": status, "notification": notification, "exitCode": code,
    }, ensure_ascii=False, separators=(",", ":")))
    return code


if __name__ == "__main__":
    sys.exit(main())
