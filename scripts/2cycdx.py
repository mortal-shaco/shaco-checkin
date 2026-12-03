#!/usr/bin/env python3
# name: 2cycdx自动签到
# cron: 45 0 * * *
# publish-path: scripts/2cycdx.py
# qinglong-notification-tasks: 核验账号配置,论坛签到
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
ACCOUNT_STEPS = ("核验账号配置", "论坛签到")
SUMMARY_LABELS = {"success": "✅ 成功", "already_complete": "☑️ 已完成",
                  "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
PUBLISH_PATH = "scripts/2cycdx.py"
OLD = "2cycd"
NEW = "2cycdx"
DEFAULT_OLD_ORIGIN = "https://www.2cycd.com"
NEW_ORIGIN = "https://www.2cycdx.com"
CREDENTIAL_FIELDS = {OLD: "CYCD_COOKIE", NEW: "CYCDX_COOKIE"}
PAGE_PATH = "/plugin.php?id=dc_signin"
SIGN_PATH = "/plugin.php?id=dc_signin:sign&inajax=1"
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
    text, _ = random_text([site.fallback], timeout=min(site.timeout, 8.0))
    return text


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
    log(f"========== {TITLE} ==========")
    log(f"🕐 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S} · 运行模式 {'断网预演' if dry else '正式运行'}")
    success = already = skipped = failed = 0
    tasks = {step: dict.fromkeys(SUMMARY_LABELS, 0) for step in ACCOUNT_STEPS}
    account_results = []
    try:
        if selected and selected not in CREDENTIAL_FIELDS:
            raise ConfigError("站点只能设置为 2cycd 或 2cycdx")
        groups = configurations(env, selected)
    except ConfigError as exc:
        log(f"❌ 配置错误 · {exc}")
        groups = []
    account_count = sum(len(accounts) for _, accounts in groups)
    log(f"📋 账号总数 {account_count}")
    processed = 0
    for site, accounts in groups:
        for index, cookie in enumerate(accounts, 1):
            processed += 1
            label = f"{site.name} 账号 {index}"
            account_started = time.monotonic()
            log(f"==== 账号 {processed}/{account_count} 开始 · {label} ====")
            log(f"{label} · 阶段 1/2 {ACCOUNT_STEPS[0]} · ✅ 站点与凭据归属已核验 · "
                f"耗时 {time.monotonic() - account_started:.2f} 秒")
            tasks[ACCOUNT_STEPS[0]]["success"] += 1
            phase_started = time.monotonic()
            log(f"{label} · 阶段 2/2 {ACCOUNT_STEPS[1]} · 开始")
            if dry:
                outcome, detail = "skipped", "预演通过，未请求网络"
            else:
                try:
                    outcome, detail = sign_account(site, cookie)
                except ConfigError as exc:
                    outcome, detail = "failed", str(exc)
                except (URLError, OSError, Unconfirmed):
                    outcome, detail = "failed", "网络或签到页面异常"
            success += outcome == "success"
            already += outcome == "already"
            skipped += outcome == "skipped"
            failed += outcome == "failed"
            state = "already_complete" if outcome == "already" else outcome
            tasks[ACCOUNT_STEPS[1]][state] += 1
            elapsed = time.monotonic() - account_started
            log(f"{label} · 阶段 2/2 {ACCOUNT_STEPS[1]} · {SUMMARY_LABELS[state]} · {detail} · "
                f"耗时 {time.monotonic() - phase_started:.2f} 秒")
            account_results.append({"index": processed, "site": site.name, "status": state, "elapsedSeconds": round(elapsed, 3)})
            log(f"📊 {label} · 签到统计 · {SUMMARY_LABELS[state]}")
            log(f"==== 账号 {processed} 结束 · 耗时 {elapsed:.2f} 秒 ====")
            log(f"📊 账号进度 {processed}/{account_count} ({100 * processed / account_count:.1f}%)")

    total = success + already + skipped + failed
    status = "configuration-error" if not groups else (
        "partial-failure" if failed and failed < total else "failure" if failed else "dry-run" if dry else "success"
    )
    code = 2 if not groups else int(failed > 0)
    totals = (success, already, skipped, failed)
    body_lines = [f"📋 共 {total} 个账号 · 状态 {status}",
                  *(f"{label} {count}" for label, count in zip(SUMMARY_LABELS.values(), totals)),
                  *(step + " · " + "，".join(f"{SUMMARY_LABELS[state]} {count}" for state, count in counts.items())
                    for step, counts in tasks.items()),
                  *(f"账号 {row['index']} · {row['site']} · {SUMMARY_LABELS[row['status']]} · 耗时 {row['elapsedSeconds']:.2f} 秒"
                    for row in account_results)]
    body = "\n".join(body_lines)
    footer, _ = random_text(dry_run=dry or not groups, timeout=3.0)
    delivery = notify(env, dry, f"{body}\n{footer}")
    log("========== 签到统计汇总 ==========")
    for line in body_lines:
        log(line)
    log(f"完成时间 {datetime.now():%Y-%m-%d %H:%M:%S} · 通知 {delivery} · 耗时 {time.monotonic() - started:.2f} 秒")
    summary = {
        "task": TITLE, "mode": "dry-run" if dry else "live", "status": status, "accounts": total,
        "success": success + already, "failed": failed,
        "tasks": {"total": total, "success": success, "alreadyComplete": already, "skipped": skipped, "failed": failed},
        "accountResults": account_results, "task_details": tasks, "notification": delivery, "exitCode": code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return code


if __name__ == "__main__":
    sys.exit(main())
