#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 阅次元论坛签到
# cron: 44 8 * * *
#
# 来源：kcenceis/abooky main.py（GPL-3.0）
# https://github.com/kcenceis/abooky
# 提交：8450f1cf16fd3c048afba41a936fc1f5bfb0885a
# SPDX-License-Identifier: GPL-3.0-only
# effectiveLicense: GPL-3.0
#
# 本维护版沿用上游 GPL-3.0 许可。Copyright (C) kcenceis / abooky contributors。
# 完整 GPL-3.0 文本见上游仓库 LICENSE。
#
"""阅次元（abooky.com）Discuz 每日签到 - 青龙维护版。

使用本人在 www.abooky.com 正常登录后的 Cookie，或配置已有的用户名与密码。
站点要求验证码、安全提问、人机验证或限流时停止，请在官网登录后更新 Cookie。
读取 k_misign 同站签到页，提交一次签到并回读榜单确认。
ABOOKY_COOKIE 按行填写完整 Cookie。旧 ABOOKY_ACCOUNT 使用用户名&密码。
ABOOKY_DRY_RUN 完全断网预演，日志和通知共用一次汇总尾句。

建议 Cron：18 8 * * *。不打印密码、Cookie、Token、验证码原文或原始响应。
"""

from __future__ import annotations

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import hashlib
import json
import os
import re
import sys
from datetime import datetime
from http.cookiejar import Cookie, CookieJar
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPCookieProcessor, Request, build_opener

SCRIPT_NAME = "阅次元论坛签到"
CATALOG_ID = "5254d901222129dc"
SCRIPT_FILENAME = "candidate.py"
BASE_URL = "https://www.abooky.com/"
MEMBER_URL = "https://www.abooky.com/member.php"
SIGN_PAGE = "https://www.abooky.com/plugin.php?id=k_misign:sign"
SIGN_URL_TMPL = (
    "https://www.abooky.com/plugin.php?id=k_misign:sign"
    "&operation=qiandao&formhash={formhash}&format=empty&inajax=1&ajaxtarget=JD_sign"
)
UA = (
    "Mozilla/5.0 (Windows NT 6.1; WOW64; Trident/7.0; rv:11.0) like Gecko"
)
HTTP_TIMEOUT = 20
DRY_RUN_ENV = "ABOOKY_DRY_RUN"
CRED_ENV = "ABOOKY_ACCOUNT"
COOKIE_ENV = "ABOOKY_COOKIE"

ICON_OK = "✅"
ICON_DONE = "☑️"
ICON_SKIP = "⏭️"
ICON_WARN = "⚠️"
ICON_FAIL = "❌"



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


def _now() -> datetime:
    return datetime.now()


def _ts(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).strftime("%H:%M:%S")


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    print(f"[{_ts()}] {msg}", flush=True)


def log_stage(index: int, title: str, detail: str = "", total: int = 4) -> None:
    suffix = f" · {detail}" if detail else ""
    icon = ICON_SKIP if detail == "跳过真实网络请求" else "📌"
    log(f"{icon} [{index}/{total}] {title}{suffix}")


def log_counts(success, done, skipped, failed):
    log(f"{ICON_OK} 成功：{success}")
    log(f"{ICON_DONE} 已完成：{done}")
    log(f"{ICON_SKIP} 跳过：{skipped}")
    log(f"{ICON_FAIL} 失败：{failed}")


def log_account_end(index, total, identity, stats, elapsed_ms, *, dry=False):
    log(f"📊 === 账号 {index}/{total} 任务统计 ===")
    log(f"📋 总数：{stats['total']}")
    log_counts(0 if dry else stats["success"], stats["alreadyComplete"], stats["skipped"], stats["failed"])
    if dry:
        log(f"📝 参数检查通过：{stats['success']}")
    log(f"👤 账号信息：{identity} · 耗时 {elapsed_ms / 1000:.3f} 秒")
    log(f"==== 账号 {index}/{total} 完成 ====")
    log(f"📊 账号进度：{index}/{total} ({index / total:.1%})")


def log_final_totals(results, dry, success, done, skipped, failed):
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(f"📋 任务统计 · 总数：{success + done + skipped + failed}")
    log_counts(0 if dry else success, done, skipped, failed)
    if dry:
        log(f"📝 参数检查通过：{success}")
    log(f"👥 账号统计 · 总数：{len(results)}")
    account_skips = sum(row.get("status") == "skipped" for row in results)
    account_failures = sum(not row.get("ok") and row.get("status") != "skipped" for row in results)
    passed = sum(bool(row.get("ok")) for row in results)
    log_counts(0 if dry else passed, 0, account_skips, account_failures)
    if dry:
        log(f"📝 预演通过：{passed}")


def log_final_state(status):
    label = {"success": "成功", "failure": "失败", "partial-failure": "部分失败",
             "configuration-error": "配置错误", "dry-run": "断网预演"}[status]
    log(f"🎉 最终状态：{label}")
    log(f"==== {SCRIPT_NAME} 完成 ====")


def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _is_dry_run() -> bool:
    return _env_truthy(DRY_RUN_ENV)


def _http_timeout() -> int:
    raw = os.getenv("ABOOKY_TIMEOUT", "").strip()
    if not raw:
        return HTTP_TIMEOUT
    try:
        value = int(raw)
    except ValueError:
        return HTTP_TIMEOUT
    return max(5, min(90, value))


def password_md5(password: str) -> str:
    """按上游 passwordHex：提交前对明文密码做 MD5。"""
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def _read_credential_raw() -> Tuple[str, str, str]:
    legacy = os.getenv(CRED_ENV,'')
    cookies = os.getenv(COOKIE_ENV,'')
    sources = ','.join(name for name,value in [(COOKIE_ENV,cookies),(CRED_ENV,legacy)] if value.strip())
    return legacy,cookies,sources


def parse_accounts(raw: str, cookies: str = '') -> List[Dict[str,str]]:
    accounts = {}
    for line_no,line in enumerate(cookies.splitlines(),1):
        if not line.strip():
            continue
        pairs = [item.strip().partition('=') for item in line.split(';') if item.strip()]
        if not pairs or any(not sep or not re.fullmatch(r'[A-Za-z0-9_.-]+',name)
                            or not value or any(not 32<=ord(char)<=126 for char in value)
                            for name,sep,value in pairs):
            raise ValueError(f'第 {line_no} 行官网 Cookie 格式无效')
        names = [name for name,_,_ in pairs]
        key = tuple(sorted(pairs) if len(names)==len(set(names)) else pairs)
        accounts.setdefault(('cookie',key),{'cookie':line.strip()})
    for line_no,line in enumerate(raw.splitlines(),1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        username,sep,password = line.partition('&')
        username,password = username.strip(),password.strip()
        if not sep or not username or not password or any(ord(char)<32 for char in username+password):
            raise ValueError(f'第 {line_no} 行旧配置应为用户名&密码')
        accounts.setdefault(('account',username),{'username':username,'password':password})
    return list(accounts.values())


def _notify_global_mode() -> str:
    raw = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if raw in {"", "auto"}:
        return "auto"
    if raw in {"1", "true", "yes", "on"}:
        return "enabled"
    if raw in {"0", "false", "no", "off"}:
        return "disabled"
    return "auto"


def _script_selectors() -> Optional[List[str]]:
    raw = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if raw is None:
        return None
    if raw.strip() == "":
        return []
    parts = re.split(r"[\s,;]+", raw.strip())
    return [p for p in parts if p]


def _selector_match(selector: str) -> bool:
    sel = selector.strip()
    if not sel:
        return False
    if sel == "*":
        return True
    candidates = {
        CATALOG_ID,
        SCRIPT_FILENAME,
        f"scripts/{SCRIPT_FILENAME}",
        "scripts/abooky_signin.py",
        "abooky_signin.py",
        SCRIPT_NAME,
    }
    sel_l = sel.lower()
    if sel in candidates or sel_l in {c.lower() for c in candidates}:
        return True
    if sel.endswith("*") and SCRIPT_FILENAME.startswith(sel[:-1]):
        return True
    return False


def _should_notify() -> bool:
    mode = _notify_global_mode()
    if mode == "disabled":
        return False
    if mode == "enabled":
        return True
    selectors = _script_selectors()
    if selectors is None:
        return True
    if not selectors:
        return False
    return any(_selector_match(s) for s in selectors)


def _load_notify_send():
    try:
        from notify import send as notify_send  # type: ignore

        return notify_send
    except Exception:
        pass
    search_dirs = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        search_dirs.append(custom)
    search_dirs.extend(["/ql/data/scripts", "/ql/scripts"])
    for directory in search_dirs:
        path = os.path.join(directory, "notify.py")
        if not os.path.isfile(path):
            continue
        try:
            import importlib.util

            spec = importlib.util.spec_from_file_location("ql_notify", path)
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            send = getattr(mod, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def send_notification(title: str, body: str) -> str:
    """发送脱敏通知；失败仅记录，不影响业务退出码。"""
    if not _should_notify():
        log("通知: 已跳过（全局开关或脚本选择未启用）")
        return "skipped"
    sender = _load_notify_send()
    if sender is None:
        log(f"{ICON_WARN} 通知: 未找到 notify.py，已跳过发送")
        return "unavailable"
    try:
        sender(title, body)
        log(f"{ICON_OK} 通知: 已发送")
        return "sent"
    except Exception as exc:
        log(f"{ICON_WARN} 通知发送失败: {type(exc).__name__}")
        return "failed"


class VerificationStop(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, url):
        return None


def require_no_verification(html):
    if re.search(r'cf-chl-|cf-turnstile|challenge-platform|updateseccode\(|(?:输入|填写|需要)验证码|验证码(?:错误|无效)|安全提问|人机验证|请求频繁|风控',
                 html,re.I):
        raise VerificationStop('阅次元要求额外验证，请在官网登录后更新本域 Cookie')


class ForumClient:
    def __init__(self, timeout: int = HTTP_TIMEOUT) -> None:
        self.timeout = timeout
        self.cj = CookieJar()
        self.opener = build_opener(NoRedirect(), HTTPCookieProcessor(self.cj))

    def use_cookie(self, value):
        for field in value.split(';'):
            if field.strip():
                name,cookie = field.strip().split('=',1)
                self.cj.set_cookie(Cookie(0,name,cookie,None,False,'www.abooky.com',False,False,
                                          '/',True,True,None,True,None,None,{},False))

    def request_bytes(
        self,
        url: str,
        method: str = "GET",
        data: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, str]] = None,
        referer: Optional[str] = None,
    ) -> bytes:
        parsed = urlsplit(url)
        if parsed.scheme!='https' or parsed.netloc!='www.abooky.com':
            raise RuntimeError("网址超出阅次元本人授权范围")
        full_url = url
        if params:
            sep = "&" if "?" in url else "?"
            full_url = f"{url}{sep}{urlencode(params)}"
        body = None
        headers = {
            "User-Agent": UA,
            "Accept": "*/*",
            "Referer": referer or "https://www.abooky.com/member.php?mod=registerqq",
            "Host": "www.abooky.com",
            "DNT": "1",
            "Connection": "close",
        }
        if data is not None:
            body = urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = Request(full_url, data=body, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                data = resp.read(1_048_577)
                if len(data)>1_048_576:
                    raise RuntimeError('站点响应超过读取上限')
                return data
        except HTTPError as exc:
            if exc.code in {403,412,418,429,503}:
                raise VerificationStop('阅次元要求验证或限制访问，请在官网完成') from None
            if exc.code==401 or 300<=exc.code<400:
                raise RuntimeError('阅次元会话失效，请在官网登录后更新 Cookie') from None
            raise RuntimeError(f'HTTP {exc.code}') from None
        except URLError as exc:
            raise RuntimeError(f"网络错误: {type(exc.reason).__name__}") from exc
        except Exception as exc:
            raise RuntimeError(f"请求失败: {type(exc).__name__}") from exc

    def request_text(
        self,
        url: str,
        method: str = "GET",
        data: Optional[Dict[str, str]] = None,
        params: Optional[Dict[str, str]] = None,
        referer: Optional[str] = None,
    ) -> str:
        raw = self.request_bytes(
            url, method=method, data=data, params=params, referer=referer
        )
        text=raw.decode('utf-8',errors='replace')
        require_no_verification(text)
        return text


def _extract_formhash(html: str) -> str:
    patterns = (
        r'name="formhash"\s+value="([^"]+)"',
        r'<input type="hidden" name="formhash" value="(.+?)"\s*/?>',
        r"formhash=([0-9a-fA-F]+)",
        r"formhash=([^\"'&>\s]+)",
    )
    for pattern in patterns:
        m = re.search(pattern, html)
        if m:
            return m.group(1)
    raise RuntimeError("未能解析 formhash")


def _extract_loginhash(html: str) -> str:
    m = re.search(r'<div id="main_messaqge_(.+?)">', html)
    if m:
        return m.group(1)
    m = re.search(r"loginhash=([0-9a-zA-Z]+)", html)
    if m:
        return m.group(1)
    raise RuntimeError("未能解析 loginhash")


def _extract_display_name(html: str, username: str) -> str:
    for pattern in (
        r"欢迎您回来[，,]\s*(.+?)[，,]",
        r'title="访问我的空间">([^<]+)</a>',
        r'id="um"[^>]*>[\s\S]*?<strong>([^<]+)</strong>',
    ):
        m = re.search(pattern, html)
        if m:
            name = m.group(1).strip()
            if name:
                return name
    return username


def _already_signed(html: str) -> bool:
    return "您的签到排名" in html


def _login_looks_failed(html: str) -> bool:
    markers = (
        "密码错误",
        "登录失败",
        "用户名不存在",
        "安全提问",
        "验证码填写错误",
        "请输入验证码",
    )
    return any(m in html for m in markers)


def verified_identity(client, account):
    page = client.request_text(SIGN_PAGE)
    if not (_already_signed(page) or re.search(r'action=logout|退出登录|欢迎您回来',page)):
        raise RuntimeError('官网会话未获确认，请在官网重新登录')
    identity = _extract_display_name(page,'')
    secrets = [account.get('password',''), account.get('cookie','')]
    secrets += [part.partition('=')[2].strip() for part in account.get('cookie','').split(';')]
    if any(secret and secret in identity for secret in secrets):
        return ''
    return identity if identity and not re.search(r'@|1[3-9][0-9]{9}|[\x00-\x1f\x7f]',identity) else ''


def login_regular(client: ForumClient, username: str, password: str) -> str:
    login_page = client.request_text(MEMBER_URL,params={'referer':'','mod':'logging','action':'login'})
    require_no_verification(login_page)
    loginhash = _extract_loginhash(login_page)
    formhash = _extract_formhash(login_page)
    reply = client.request_text(
        MEMBER_URL,method='POST',params={'mod':'logging','action':'login','loginsubmit':'yes',
                                         'loginhash':loginhash,'inajax':'1'},
        data={'formhash':formhash,'questionid':'0','answer':'','username':username,
              'password':password_md5(password),'referer':'https://www.abooky.com/./'})
    if _login_looks_failed(reply):
        raise RuntimeError('普通登录未获确认，请在官网完成登录')
    return verified_identity(client,{'username':username,'password':password})


def perform_sign(client: ForumClient) -> Dict[str, Any]:
    sign_page = client.request_text(SIGN_PAGE)
    if _already_signed(sign_page):
        return {
            "already_signed": True,
            "sign_message": "今日已签到（检测到签到排名）",
        }
    formhash = _extract_formhash(sign_page)
    client.request_text(SIGN_URL_TMPL.format(formhash=formhash))
    confirm = client.request_text(SIGN_PAGE)
    if not _already_signed(confirm):
        # 兼容上游：部分站点 ajax 成功但排名文案延迟；再看一次按钮态
        if "JD_sign" in confirm and "qiandao" in confirm.lower():
            raise RuntimeError("签到失败：回读页仍可发起签到")
        raise RuntimeError("签到失败：回读页未出现签到排名")
    return {
        "already_signed": False,
        "sign_message": "签到成功（回读确认出现签到排名）",
    }


def login_and_sign(username: str, password: str, timeout: int) -> Dict[str, Any]:
    client = ForumClient(timeout=timeout)
    identity = login_regular(client, username, password)
    outcome = perform_sign(client)
    outcome["identity"] = identity
    return outcome


def run_account_dry(
    index: int, total: int, account: Dict[str, str]
) -> Dict[str, Any]:
    started = _now()
    label = f"账号{index}"
    log(f"==== 账号 {index}/{total} 开始 ====")
    stats = {
        "total": 4,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    result: Dict[str, Any] = {
        "index": index,
        "identity": label,
        "ok": True,
        "status": "success",
        "message": "预演通过",
        "elapsedMs": 0,
    }

    log_stage(1, "校验账号格式", "官网 Cookie 或普通账号配置已提供")
    stats["success"] += 1
    log(f"  {ICON_OK} 格式有效（不输出凭据）")

    log_stage(2, "预演官网会话", "跳过真实网络请求")
    stats["skipped"] += 1
    log(f"  {ICON_SKIP} 断网预演：核对 www.abooky.com 官网会话计划")

    log_stage(3, "预演签到", "跳过真实网络请求")
    stats["skipped"] += 1
    log(f"  {ICON_SKIP} 断网预演：将执行 k_misign 签到并以签到排名回读确认")

    log_stage(4, "预演汇总", "不声明业务成功")
    stats["skipped"] += 1
    log(f"  {ICON_SKIP} 断网预演完成")

    elapsed = int((_now() - started).total_seconds() * 1000)
    result["elapsedMs"] = elapsed
    result["stats"] = stats
    log_account_end(index, total, result["identity"], stats, elapsed, dry=True)
    return result


def run_account_live(
    index: int, total: int, account: Dict[str, str], timeout: int
) -> Dict[str, Any]:
    started = _now()
    label = f"账号{index}"
    log(f"==== 账号 {index}/{total} 开始 ====")
    stats = {
        "total": 3,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    result: Dict[str, Any] = {
        "index": index,
        "identity": label,
        "ok": False,
        "status": "failure",
        "message": "",
        "elapsedMs": 0,
        "stats": stats,
    }
    try:
        log_stage(1, "校验账号格式", total=3)
        if not account.get("cookie") and (not account.get("username") or not account.get("password")):
            raise RuntimeError("账号凭据不完整")
        stats["success"] += 1
        log(f"  {ICON_OK} 参数就绪（不输出凭据）")

        stage2_start = _now()
        log_stage(2, "核对本人官网会话", total=3)
        client = ForumClient(timeout=timeout)
        if account.get('cookie'):
            client.use_cookie(account['cookie'])
            identity = verified_identity(client,account)
        else:
            identity = login_regular(client,account['username'],account['password'])
        identity = identity or label
        result["identity"] = identity
        stage2_ms = int((_now() - stage2_start).total_seconds() * 1000)
        log(f"  {ICON_OK} 登录成功，身份: {identity}（耗时 {stage2_ms}ms）")
        stats["success"] += 1

        stage3_started = _now()
        log_stage(3, "执行并确认签到", total=3)
        outcome = perform_sign(client)
        stage3_ms = int((_now()-stage3_started).total_seconds()*1000)
        sign_msg = f"{outcome.get('sign_message') or ''}（耗时 {stage3_ms}ms）"
        if outcome.get("already_signed"):
            stats["alreadyComplete"] += 1
            log(f"  {ICON_DONE} {sign_msg}")
            result["message"] = sign_msg
        else:
            stats["success"] += 1
            log(f"  {ICON_OK} {sign_msg}")
            result["message"] = sign_msg
        result["ok"] = True
        result["status"] = "success"
    except Exception as exc:
        stats["failed"] += 1
        result["ok"] = False
        result["status"] = "failure"
        result["message"] = str(exc)[:200] if isinstance(exc,RuntimeError) else "站点操作异常，详细信息已隐藏"
        result["verificationStop"] = isinstance(exc,VerificationStop)
        log(f"  {ICON_FAIL} {result['message']}")

    elapsed = int((_now() - started).total_seconds() * 1000)
    result["elapsedMs"] = elapsed
    log_account_end(index, total, result["identity"], stats, elapsed)
    return result


def main() -> int:
    task_start = _now()
    dry = _is_dry_run()
    mode = "dry-run" if dry else "live"
    timeout = _http_timeout()

    log(f"==== {SCRIPT_NAME} 开始 ====")
    log(f"🕐 开始时间：{_iso(task_start)}")
    log(f"🎯 运行模式：{'断网预演' if dry else '正式执行'}")
    log(f"目录 ID: {CATALOG_ID}")

    notify_status = "pending"
    exit_code = 0
    account_results: List[Dict[str, Any]] = []
    config_error = False
    summary_status = "success"

    try:
        raw, cookies, source_name = _read_credential_raw()
        if not source_name:
            config_error = True
            exit_code = 2
            summary_status = "configuration-error"
            log(f"{ICON_FAIL} 未配置必填环境变量 {CRED_ENV}")
            log(
                f"获取方式: 在青龙环境变量中新增 {CRED_ENV}，"
                "每行一个账号，填写本人官网 Cookie 或旧的 用户名&密码"
            )
            log("账号数量：0")
        else:
            log(f"凭据来源: {source_name}（内容已脱敏）")
            try:
                accounts = parse_accounts(raw,cookies)
            except ValueError as exc:
                config_error = True
                exit_code = 2
                summary_status = "configuration-error"
                log(f"{ICON_FAIL} 账号解析失败: {exc}")
                accounts = []

            log(f"账号数量：{len(accounts)}")
            if not config_error and not accounts:
                config_error = True
                exit_code = 2
                summary_status = "configuration-error"
                log(f"{ICON_FAIL} 未解析到任何有效账号")

            if not config_error:
                total = len(accounts)
                stopped = False
                for idx, acc in enumerate(accounts, start=1):
                    if stopped:
                        log(f"==== 账号 {idx}/{total} 开始 ====")
                        log(f"{ICON_SKIP} 服务已要求验证或限制请求，跳过该账号")
                        log_account_end(idx, total, f"账号{idx}",
                                        {"total": 3, "success": 0, "alreadyComplete": 0, "skipped": 3, "failed": 0}, 0)
                        ar={'index':idx,'identity':f'账号{idx}','ok':False,'status':'skipped',
                            'message':'服务要求验证后停止','elapsedMs':0,'stats':{'skipped':3}}
                    elif dry:
                        ar = run_account_dry(idx, total, acc)
                    else:
                        ar = run_account_live(idx, total, acc, timeout=timeout)
                    account_results.append(ar)
                    stopped |= bool(ar.get("verificationStop"))

                failed = [a for a in account_results if a.get("status")=="failure"]
                succeeded = [a for a in account_results if a.get("ok")]
                if failed and succeeded:
                    summary_status = "partial-failure"
                    exit_code = 1
                elif failed:
                    summary_status = "failure"
                    exit_code = 1
                else:
                    summary_status = "dry-run" if dry else "success"
                    exit_code = 0
    except Exception as exc:
        config_error = True
        exit_code = 2
        summary_status = "configuration-error"
        log(f"{ICON_FAIL} 本地运行异常，详情已隐藏")

    task_end = _now()
    elapsed_ms = int((task_end - task_start).total_seconds() * 1000)
    ok_count = sum(1 for a in account_results if a.get("ok"))
    fail_count = sum(a.get("status")=="failure" for a in account_results)
    skipped_count = sum(a.get("status")=="skipped" for a in account_results)
    total_accounts = len(account_results)

    sub_success = sum(
        int((a.get("stats") or {}).get("success") or 0) for a in account_results
    )
    sub_fail = sum(
        int((a.get("stats") or {}).get("failed") or 0) for a in account_results
    )
    sub_skip = sum(
        int((a.get("stats") or {}).get("skipped") or 0) for a in account_results
    )
    sub_done = sum(
        int((a.get("stats") or {}).get("alreadyComplete") or 0)
        for a in account_results
    )
    log_final_totals(account_results, dry, sub_success, sub_done, sub_skip, sub_fail)
    log(f"⏱️ 总耗时：{elapsed_ms / 1000:.3f} 秒")
    log(f"🕐 完成时间：{_iso(task_end)}")

    if dry and not config_error:
        event = "dry-run"
    elif config_error:
        event = "configuration-error"
    elif fail_count and ok_count:
        event = "partial-failure"
    elif fail_count:
        event = "failure"
    else:
        event = "success"

    lines = [
        f"任务: {SCRIPT_NAME}",
        f"模式: {mode}",
        f"事件: {event}",
        f"账号总数: {total_accounts if not config_error else 0}",
        f"{'预演通过' if dry else '成功'}: {ok_count}",
        f"失败: {fail_count}",
        f"状态: {summary_status}",
    ]
    for a in account_results:
        lines.append(
            f"- {a.get('identity')}: {a.get('status')} / {a.get('message', '')[:80]}"
        )
    body = "\n".join(lines)
    _ql_run_footer, _ = random_text(dry_run=dry or config_error or any(a.get("verificationStop") for a in account_results), timeout=3.0)
    notify_status = send_notification(SCRIPT_NAME, (body + "\n" + _ql_run_footer))
    log(f"📢 通知状态：{notify_status}")

    if dry and not config_error:
        print("DRY_RUN_OK")

    log_final_state(summary_status)
    task_summary = {
        "accountStatistics": {
            "total": total_accounts,
            "success": 0 if dry else ok_count,
            "dryRunPassed": ok_count if dry else 0,
            "failed": fail_count,
            "skipped": sum(row.get("status") == "skipped" for row in account_results),
        },
        "taskStatistics": {
            "total": sub_success + sub_done + sub_skip + sub_fail,
            "success": 0 if dry else sub_success,
            "configurationChecks": sub_success if dry else 0,
            "alreadyComplete": sub_done,
            "skipped": sub_skip,
            "failed": sub_fail,
        },
        "script": SCRIPT_NAME,
        "catalogId": CATALOG_ID,
        "mode": mode,
        "status": summary_status,
        "accountsTotal": total_accounts if not config_error else 0,
        "accountsSuccess": ok_count,
        "accountsFailed": fail_count,
        "accountsSkipped": skipped_count,
        "elapsedMs": elapsed_ms,
        "notify": notify_status,
        "dryRun": dry,
        "exitCode": exit_code,
    }
    print(f"TASK_SUMMARY={json.dumps(task_summary, ensure_ascii=False)}")
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
