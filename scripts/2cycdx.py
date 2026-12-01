#!/usr/bin/env python3
# name: 2cycdx自动签到
# cron: 45 0 * * *
# publish-path: scripts/2cycdx.py
# SPDX-License-Identifier: MIT
# Copyright (c) 2024 Tgkkez
# Copyright (c) 2023 Ripple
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
两个已审查来源按仓库根 MIT 许可分发，保留上游脚本内原始署名及许可声明：
Tgkkez/2cycdx_Autosignin @ 9afc3b1513b1f0c683e0eda992c1c33d627d9996
  Author: Tgkkez
  Author URI: https://github.com/Tgkkez/2cycdx_Autosignin
  Version: 1.0.1
CelestialRipple/2cycd_Autosignin @ 3f63607d36719166c8deb012357d7b8945dc62cc
  Author: Ripple
  Author URI: https://hiripple.com/
  Version: 1.0.0
两份脚本的原始 License: GNU General Public License v3.0
License URI: https://www.gnu.org/licenses/gpl-3.0.html

CYCDX_COOKIE 绑定 2cycdx.com，CYCD_COOKIE 绑定 2cycd.com，每行一个账号。
仅在用 --site 或 CYCD_SITE 选定站点、或用 CYCD_BASE_URL 明确选定旧站时，
允许该站点回退到 cycd_cookie。保持旧站 00:00 窗口可用 --site 2cycd。
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


TITLE = "二次元虫洞论坛签到"
PUBLISH_PATH = "scripts/2cycdx.py"
OLD = "2cycd"
NEW = "2cycdx"
DEFAULT_OLD_ORIGIN = "https://www.2cycd.com"
NEW_ORIGIN = "https://www.2cycdx.com"
CREDENTIAL_FIELDS = {OLD: "CYCD_COOKIE", NEW: "CYCDX_COOKIE"}
PAGE_PATH = "/plugin.php?id=dc_signin"
SIGN_PATH = "/plugin.php?id=dc_signin:sign&inajax=1"
HITOKOTO_URL = "https://v1.hitokoto.cn/?encode=json"
DEFAULT_TEXT = "记上一笔，hold住我的快乐！"
OLD_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
)
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
ALREADY = ("您今日已经签过到", "今日已签到", "今日已经签到", "今天已签到", "今天已经签到", "今日已签过到")
DENIED = (
    "签到失败", "未签到成功", "并未签到成功", "没有签到成功", "尚未签到成功", "未能签到成功",
    "签到未成功", "无法签到", "请先登录", "您尚未登录", "您还未登录", "未登录",
)
NOTIFY_ALIASES = (
    "4a0d6e0728deb3f6", "00e71cec355af1fb", PUBLISH_PATH,
    "scripts/2cycd.py", "scripts/2cycdx_signin.py", "2cycdx.py", "2cycd.py", "2cycdx_signin.py",
    "2cycd", "2cycdx", "2cycd 论坛自动签到", "2cycd 自动签到", "2cycdx自动签到",
)

NOTIFY_PROGRAM = """
import importlib.util
import os
from pathlib import Path
import sys

try:
    from notify import send
except ImportError:
    send = None
    roots = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if os.environ.get("QINGLONG_NOTIFY_DIR"):
        roots.insert(0, Path(os.environ["QINGLONG_NOTIFY_DIR"]))
    for root in roots:
        path = root / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("qinglong_local_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            break
if not callable(send):
    sys.exit(3)
sys.exit(1 if send(sys.argv[1], sys.stdin.read()) is False else 0)
"""


class ConfigError(ValueError):
    pass


class Unconfirmed(ValueError):
    pass


@dataclass(frozen=True)
class Site:
    name: str
    origin: str
    timeout: float
    read_attempts: int
    fallback: str


def log(message: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def normalized(value) -> str:
    return " ".join(value.split()) if isinstance(value, str) else ""


def old_origin(raw: str) -> str:
    if any(ord(char) <= 32 or ord(char) == 127 for char in raw):
        raise ConfigError("CYCD_BASE_URL 必须是旧站的 HTTPS 地址")
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        valid = (
            parsed.scheme == "https" and host and re.fullmatch(r"[a-z0-9.-]+", host)
            and (host == "2cycd.com" or host.endswith(".2cycd.com"))
            and parsed.username is None and parsed.password is None
            and parsed.port in (None, 443) and parsed.netloc.lower() in {host, f"{host}:443"}
            and parsed.path in ("", "/") and not parsed.query and not parsed.fragment
        )
    except ValueError:
        valid = False
    if not valid:
        raise ConfigError("CYCD_BASE_URL 必须是 2cycd.com 域内的官方 HTTPS 站点根地址")
    return f"https://{parsed.netloc.lower()}"


def bounded(env, name, convert, default, minimum, maximum):
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = convert(raw)
    except ValueError:
        raise ConfigError(f"{name} 的数字格式无效") from None
    if not minimum <= value <= maximum:
        raise ConfigError(f"{name} 取值必须在 {minimum} 到 {maximum} 之间")
    return value


def cookie_identity(cookie: str) -> tuple[str, ...]:
    return tuple(sorted(part.strip() for part in cookie.split(";") if part.strip()))


def read_accounts(raw: str, field: str) -> dict[tuple[str, ...], str]:
    accounts = {}
    for line in raw.split("\n"):
        cookie = line.removesuffix("\r").strip(" ")
        if not cookie:
            continue
        if any(ord(char) < 32 or ord(char) == 127 for char in cookie) or "=" not in cookie:
            raise ConfigError(f"{field} 每个非空行须为完整 Cookie，且不得包含控制字符")
        accounts.setdefault(cookie_identity(cookie), cookie)
    return accounts


def configured_accounts(env, selected):
    old_url = env.get("CYCD_BASE_URL", "").strip()
    dedicated = {name: env.get(field, "") for name, field in CREDENTIAL_FIELDS.items()}
    legacy = env.get("cycd_cookie", "")
    active = [selected] if selected else [name for name in (NEW, OLD) if dedicated[name].strip()]
    if legacy.strip() and not selected and old_url and not dedicated[OLD].strip():
        active.append(OLD)
    if not active:
        if legacy.strip():
            raise ConfigError("旧变量 cycd_cookie 的站点不明确，请指定 --site、CYCD_SITE，或填写站点专用变量")
        raise ConfigError("请设置 CYCDX_COOKIE 或 CYCD_COOKIE")
    parsed_accounts = {}
    for name in active:
        field = CREDENTIAL_FIELDS[name]
        raw = dedicated[name]
        if not raw.strip():
            if legacy.strip() and (name == OLD or not old_url):
                field, raw = "cycd_cookie", legacy
            else:
                raise ConfigError(f"所选站点暂无明确归属的账号，请设置 {field}")
        parsed_accounts[name] = read_accounts(raw, field)
        if not parsed_accounts[name]:
            raise ConfigError(f"{field} 缺少账号")

    identities = {
        name: set(parsed_accounts[name]) if name in parsed_accounts else {
            cookie_identity(line) for line in dedicated[name].splitlines() if line.strip()
        }
        for name in (OLD, NEW)
    }
    if identities[OLD].intersection(identities[NEW]):
        raise ConfigError("两个站点的账号配置存在相同 Cookie，请改为各自站点的独立会话")
    return {name: list(accounts.values()) for name, accounts in parsed_accounts.items()}


def configurations(env, selected):
    accounts = configured_accounts(env, selected)
    sites = {}
    for name in accounts:
        if name == OLD:
            fallback = normalized(env.get("CYCD_FALLBACK_TEXT"))
            sites[name] = Site(
                OLD, old_origin(env.get("CYCD_BASE_URL", "").strip() or DEFAULT_OLD_ORIGIN),
                bounded(env, "CYCD_TIMEOUT", float, 10.0, 1, 60),
                bounded(env, "CYCD_RETRIES", int, 3, 1, 5),
                fallback if 0 < len(fallback) <= 280 else DEFAULT_TEXT,
            )
        else:
            fallback = normalized(env.get("CYCD_LOCAL_TEXT"))
            if len(fallback) > 280:
                raise ConfigError("CYCD_LOCAL_TEXT 不得超过 280 字")
            sites[name] = Site(NEW, NEW_ORIGIN, 15.0, 1, fallback or DEFAULT_TEXT)
    return [(sites[name], cookies) for name, cookies in accounts.items()]


class ForumRedirects(HTTPRedirectHandler):
    def __init__(self, allow_same_origin_get: bool):
        self.allow_same_origin_get = allow_same_origin_get

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if (
            not self.allow_same_origin_get or req.get_method() != "GET"
            or new.scheme != "https" or new.netloc.lower() != old.netloc.lower()
        ):
            raise HTTPError(req.full_url, code, "拒绝切换站点或重定向提交", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request_text(url, *, headers, timeout, limit=1048576, data=None, charset="utf-8", redirects=False):
    request = Request(url, headers=headers, data=data)
    with build_opener(ForumRedirects(redirects)).open(request, timeout=timeout) as response:
        payload = response.read(limit + 1)
        if len(payload) > limit:
            raise Unconfirmed("响应超过安全大小限制")
        declared = response.headers.get_content_charset()
        meta = re.search(br"charset\s*=\s*[\"']?([\w-]+)", payload[:8192], re.I)
        candidates = [declared, meta.group(1).decode("ascii") if meta else None, charset, "utf-8", "gb18030"]
        for encoding in candidates:
            if not encoding:
                continue
            if encoding.lower() in {"gbk", "gb2312"}:
                encoding = "gb18030"
            try:
                return payload.decode(encoding), encoding
            except (LookupError, UnicodeDecodeError):
                continue
    raise Unconfirmed("响应字符编码无法识别")


class ForumPage(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.formhash = None
        self.text = []
        self.identity = []
        self.in_identity = False
        self.identity_container = False
        self.hidden_tag = None
        self.feed(re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", raw, flags=re.S))

    def handle_starttag(self, tag, attrs):
        if self.hidden_tag:
            return
        if tag in {"script", "style", "template", "head"}:
            self.hidden_tag = tag
            return
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") == "formhash":
            self.formhash = attrs.get("value")
        if "vwmy" in (attrs.get("class") or "").split():
            self.identity_container = True
        if tag == "a" and self.identity_container:
            self.in_identity = True

    def handle_endtag(self, tag):
        if self.hidden_tag:
            if tag == self.hidden_tag:
                self.hidden_tag = None
            return
        if tag == "a":
            self.in_identity = False
            self.identity_container = False
        elif tag == "strong":
            self.identity_container = False

    def handle_data(self, data):
        if not self.hidden_tag:
            self.text.append(data)
            if self.in_identity:
                self.identity.append(data)

    def result(self, *, submitted):
        text = re.sub(r"\s+", "", "".join(self.text))
        denied = any(marker in text for marker in DENIED)
        if submitted and ("登录后" in text or "本次未签到" in text):
            denied = True
        if denied or re.search(r"(请|尚|仍|并)?未(?:能)?签到成功", text):
            return "failed"
        if any(marker in text for marker in ALREADY):
            return "already"
        if submitted and ("签到成功" in text or text.strip("。，！!") == "已经签到"):
            return "already" if text.strip("。，！!") == "已经签到" else "success"
        return "unconfirmed"


def forum_request(site, cookie, data=None, charset="utf-8"):
    page = site.origin + PAGE_PATH
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*", "Cookie": cookie, "Referer": page}
    if site.name == OLD:
        headers.update({
            "User-Agent": OLD_USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9", "Cache-Control": "no-cache",
            "Pragma": "no-cache", "Host": urlsplit(site.origin).netloc,
        })
    url = page
    if data is not None:
        url = site.origin + SIGN_PATH
        headers.update({"Content-Type": "application/x-www-form-urlencoded", "Origin": site.origin})
        data = urlencode(data, encoding=charset).encode("ascii")
    raw, encoding = request_text(
        url, headers=headers, timeout=site.timeout, data=data, charset=charset,
        redirects=site.name == NEW and data is None,
    )
    return ForumPage(raw), encoding


def signin_text(site):
    try:
        raw, _ = request_text(
            HITOKOTO_URL, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
            timeout=min(site.timeout, 8.0), limit=16384, redirects=site.name == NEW,
        )
        quote = json.loads(raw)
        text = normalized(quote.get("hitokoto"))
        attribution = normalized(quote.get("from_who"))
        source = normalized(quote.get("from"))
        if source:
            attribution += f"《{source}》"
        separator = " —— " if normalized(quote.get("from_who")) else " ——"
        result = text + separator + attribution if attribution else text
        if text and len(result) <= 280:
            return result
    except (HTTPError, URLError, TimeoutError, ValueError, AttributeError, OSError):
        pass
    return site.fallback


def preflight(site, cookie):
    for attempt in range(site.read_attempts):
        try:
            page, encoding = forum_request(site, cookie)
            outcome = page.result(submitted=False)
            if outcome == "already":
                return page, encoding, outcome
            if outcome == "failed":
                raise ConfigError("页面要求重新登录或明确拒绝签到")
            pattern = r"[A-Za-z0-9_-]{1,256}" if site.name == OLD else r"[A-Za-z0-9]+"
            if not re.fullmatch(pattern, (page.formhash or "").strip()):
                raise Unconfirmed("签到页面未提供有效表单参数")
            return page, encoding, outcome
        except (URLError, OSError, Unconfirmed):
            if attempt + 1 == site.read_attempts:
                raise
            time.sleep(min(2 ** attempt, 4))


def sign_account(site, cookie):
    content = signin_text(site) if site.name == OLD else None
    page, encoding, outcome = preflight(site, cookie)
    identity = normalized("".join(page.identity))
    if (
        site.name == NEW and identity and len(identity) <= 80
        and not re.search(r"1[3-9]\d{9}|@|=", identity) and identity not in cookie
    ):
        log(f"官方用户名 {identity}")
    if outcome == "already":
        return "already", "当前页面确认今日已签到"
    if content is None:
        content = signin_text(site)
    form = {
        "formhash": page.formhash.strip(), "signsubmit": "yes", "handlekey": "signin",
        "emotid": "11", "referer": site.origin + PAGE_PATH, "content": content,
    }
    form_encoding = "utf-8" if site.name == OLD else encoding
    try:
        response, _ = forum_request(site, cookie, form, form_encoding)
        outcome = response.result(submitted=True)
        if outcome == "success":
            return "success", "服务端确认签到成功"
        if outcome == "already":
            return "already", "服务端确认今日已签到"
        if outcome == "failed":
            return "failed", "服务端拒绝签到"
    except (UnicodeError, LookupError):
        return "failed", "签到文案无法用该站点的表单编码提交"
    except (URLError, OSError, Unconfirmed):
        pass
    # The POST may already have committed. Only read for confirmation, even on error.
    try:
        confirmation, _ = forum_request(site, cookie)
        if confirmation.result(submitted=False) == "already":
            return "already", "提交响应未确认，回读页面确认今日已签到"
    except (URLError, OSError, Unconfirmed):
        pass
    return "failed", "签到提交结果未确认，已停止重复提交"


def notify(env, dry, body):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    aliases = tuple(alias.lower() for alias in NOTIFY_ALIASES)
    selectors = re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "").strip().lower())
    selected = any(fnmatch.fnmatchcase(alias, selector) for selector in selectors for alias in aliases)
    if switch not in ON and (switch not in {"", "auto"} or not selected):
        return "skipped"
    if dry:
        return "preview"
    safe_env = {
        key: value for key, value in env.items()
        if key not in {"cycd_cookie", "CYCD_COOKIE", "CYCDX_COOKIE", "PYTHONINSPECT", "PYTHONPATH"}
    }
    try:
        result = subprocess.run(
            [sys.executable, "-c", NOTIFY_PROGRAM, TITLE], env=safe_env, input=body, text=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=20,
            cwd=Path(__file__).resolve().parent,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")


def main(argv=None, env=None):
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--site", metavar="{2cycd,2cycdx}", help="只执行明确指定的站点")
    args = parser.parse_args(argv)
    selected = args.site if args.site is not None else env.get("CYCD_SITE", "").strip()
    dry = env.get("CYCD_DRY_RUN", "").strip().lower() in ON
    started = time.monotonic()
    success = already = skipped = failed = 0
    try:
        if selected and selected not in CREDENTIAL_FIELDS:
            raise ConfigError("站点只能设置为 2cycd 或 2cycdx")
        groups = configurations(env, selected)
    except ConfigError as exc:
        log(f"配置错误 {exc}")
        groups = []
    for site, accounts in groups:
        for index, cookie in enumerate(accounts, 1):
            label = f"{site.name} 账号 {index}"
            account_started = time.monotonic()
            log(f"{label} · {'断网预演' if dry else '读取今日签到状态'}")
            if dry:
                skipped += 1
                log(f"{label} · 预演通过，未请求网络")
                continue
            try:
                outcome, detail = sign_account(site, cookie)
            except ConfigError as exc:
                outcome, detail = "failed", str(exc)
            except (URLError, OSError, Unconfirmed):
                outcome, detail = "failed", "网络或签到页面异常"
            success += outcome == "success"
            already += outcome == "already"
            failed += outcome == "failed"
            log(f"{label} · {detail}，耗时 {time.monotonic() - account_started:.2f} 秒")

    total = success + already + skipped + failed
    status = "configuration-error" if not groups else (
        "partial-failure" if failed and failed < total else "failure" if failed else "dry-run" if dry else "success"
    )
    code = 2 if not groups else int(failed > 0)
    body = f"状态 {status}，共 {total} 个账号，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}"
    delivery = notify(env, dry, body)
    log(f"{body}，通知 {delivery}，耗时 {time.monotonic() - started:.2f} 秒")
    summary = {
        "task": TITLE, "mode": "dry-run" if dry else "live", "status": status, "accounts": total,
        "success": success + already, "failed": failed,
        "tasks": {"total": total, "success": success, "alreadyComplete": already, "skipped": skipped, "failed": failed},
        "notification": delivery, "exitCode": code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return code


if __name__ == "__main__":
    sys.exit(main())
