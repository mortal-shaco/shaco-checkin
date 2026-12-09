#!/usr/bin/env python3
# name: 棱角论坛每日签到
# cron: 3 8 * * *
# qinglong-notification-tasks: 签到状态查询,每日签到
# SPDX-License-Identifier: MIT
# 上游：seklure/ywhack_sign，auto_signin.py
# https://github.com/seklure/ywhack_sign/blob/dc3ecfac2425670b001473ff16e3a648d75519ae/auto_signin.py
"""棱角论坛签到。将浏览器已登录请求的 Cookie 值填入 YWHACK_COOKIE，每行一个账号。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import builtins
import contextlib
import datetime as dt
import fnmatch
import http.cookiejar
import importlib
import importlib.util
import json
import os
import re
import secrets
import shlex
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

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


TITLE = "棱角论坛每日签到"
CATALOG_ID = "406a6eeef30cd3de"
TASKS = ("签到状态查询", "每日签到")
LABELS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
HOST = "forum.ywhack.com"
BASE = f"https://{HOST}"
SIGNIN_URL = f"{BASE}/signin.php"
JSON_URL = f"{SIGNIN_URL}?format=json"
HTTP_TIMEOUT = 25
MAX_HTTP_BODY = 2 * 1024 * 1024

DEFAULT_HEADERS = {
    "accept": "*/*",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,zh-TW;q=0.7",
    "cache-control": "no-cache",
    "dnt": "1",
    "origin": BASE,
    "pragma": "no-cache",
    "priority": "u=1, i",
    "referer": SIGNIN_URL,
    "sec-ch-ua": '"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "user-agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36"
    ),
    "x-requested-with": "XMLHttpRequest",
}
ALREADY_TEXT = re.compile(
    r"^(?:(?:今天|今日|您)?(?:已签到|已经签到)|重复签到|明天再来|明日再来|请勿重复签到)"
    r"(?=$|[了\s。！!，,：:；;])"
)


class TaskError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        # argparse 的原始错误可能带有命令行凭据。
        raise TaskError(2, "命令参数无效，请查看 --help")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class Outcome:
    status: str
    detail: str
    elapsed: float = 0.0
    exit_code: int = 0


@dataclass
class SigninPage:
    uid: str
    state: str
    formhash: str
    streak: str


def env_switch(name: str) -> bool:
    value = os.environ.get(name, "").strip().lower()
    if value and value not in ENABLED | DISABLED:
        raise TaskError(2, f"{name} 需要填写 1 或 0")
    return value in ENABLED


def parse_cookie(raw: str) -> dict[str, str]:
    raw = re.sub(r"^cookie:\s*", "", raw.strip(), count=1, flags=re.I)
    cookies = {}
    for part in raw.split(";"):
        if not part.strip():
            continue
        name, delimiter, value = part.strip().partition("=")
        name, value = name.strip(), value.strip()
        unquoted = value[1:-1] if value.startswith('"') and value.endswith('"') else value
        if (
            not delimiter
            or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
            or not re.fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*", unquoted)
            or (name in cookies and cookies[name] != value)
        ):
            raise TaskError(2, "Cookie 格式无效，请重新复制已登录请求中的 Cookie")
        cookies[name] = value
    if not cookies.get("Iyf_auth", "").strip('"'):
        raise TaskError(2, "Cookie 缺少 Iyf_auth 登录字段，请重新登录并复制")
    return cookies


def collect_accounts(raw: str) -> list[dict[str, str] | TaskError]:
    accounts = []
    seen = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            cookies = parse_cookie(line)
        except TaskError as error:
            accounts.append(error)
            continue
        auth = cookies["Iyf_auth"].strip('"')
        if auth not in seen:
            accounts.append(cookies)
            seen.add(auth)
    return accounts


def read_curl(value: str) -> tuple[str, dict[str, str]]:
    """只解析复制的文本。不会启动 cURL，也不会写出凭据或快照。"""
    try:
        if not re.match(r"^\s*curl(?:\.exe)?\s+", value):
            path = Path(value).expanduser()
            if not path.is_file():
                raise TaskError(2, "无法读取 cURL 快照")
            with path.open(encoding="utf-8-sig") as stream:
                value = stream.read(262_145)
        if len(value) > 262_144:
            raise TaskError(2, "cURL 快照过大")
        tokens = shlex.split(re.sub(r"[\\^]\s*\r?\n", " ", value))
    except (OSError, ValueError, RuntimeError):
        raise TaskError(2, "无法解析 cURL 快照") from None
    if not tokens or tokens[0] not in {"curl", "curl.exe"}:
        raise TaskError(2, "请输入浏览器复制的 cURL 快照")

    cookie = ""
    headers = {}
    target_found = False
    args = iter(tokens[1:])
    for arg in args:
        if arg in {SIGNIN_URL, JSON_URL}:
            target_found = True
        elif arg in {"-b", "--cookie"}:
            cookie = next(args, "")
        elif arg in {"-A", "--user-agent"}:
            headers["user-agent"] = next(args, "")
        elif arg in {"-H", "--header"}:
            key, _, header = next(args, "").partition(":")
            key = key.strip().lower()
            if key == "cookie":
                cookie = header.strip()
            elif key in DEFAULT_HEADERS and key not in {"origin", "referer"}:
                headers[key] = header.strip()
    if not target_found:
        raise TaskError(2, "cURL 快照的请求地址应为棱角论坛签到页")
    return cookie, headers


def request_headers(args, imported: dict[str, str]) -> dict[str, str]:
    headers = DEFAULT_HEADERS | imported
    headers["user-agent"] = (
        args.ua or imported.get("user-agent") or os.environ.get("YWHACK_UA")
        or DEFAULT_HEADERS["user-agent"]
    )
    if any(not re.fullmatch(r"[\x20-\x7e]+", value) for value in headers.values()):
        raise TaskError(2, "请求头格式无效，请使用浏览器复制的请求头")
    return headers


def build_opener(cookies: dict[str, str], no_proxy: bool) -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar()
    for name, value in cookies.items():
        jar.set_cookie(http.cookiejar.Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=HOST, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=True, expires=None, discard=True,
            comment=None, comment_url=None, rest={},
        ))
    handlers = [NoRedirect(), urllib.request.HTTPCookieProcessor(jar)]
    if no_proxy:
        handlers.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handlers)


def fetch(opener, headers, formhash=None) -> str:
    url = SIGNIN_URL
    data = None
    if formhash is not None:
        url = JSON_URL
        boundary = "----WebKitFormBoundary" + secrets.token_hex(8)
        data = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="formhash"\r\n\r\n'
            f'{formhash}\r\n--{boundary}\r\nContent-Disposition: form-data; name="signsubmit"\r\n\r\n'
            f'yes\r\n--{boundary}--\r\n'
        ).encode("utf-8")
        headers = headers | {"content-type": f"multipart/form-data; boundary={boundary}"}

    request = urllib.request.Request(url, data=data, headers=headers)
    attempts = 3 if data is None else 1
    for attempt in range(attempts):
        try:
            with opener.open(request, timeout=HTTP_TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError(1, f"请求返回 HTTP {response.status}")
                body = response.read(MAX_HTTP_BODY + 1)
                if len(body) > MAX_HTTP_BODY:
                    raise TaskError(1, "论坛响应超过大小限制")
                charset = response.headers.get_content_charset() or "utf-8"
                return body.decode(charset, errors="replace")
        except urllib.error.HTTPError as error:
            error.close()
            raise TaskError(1, f"请求返回 HTTP {error.code}") from None
        except (TimeoutError, OSError, ValueError, LookupError):
            if attempt + 1 == attempts:
                reason = "签到请求未获确认，为避免重复提交未重试" if data else "查询签到页失败"
                raise TaskError(1, reason) from None
            time.sleep(2 * (attempt + 1))


class SigninParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self.form = None
        self.button = None
        self.ignored_tag = None
        self.page_text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"script", "style"}:
            self.ignored_tag = tag
        elif tag == "form" and "data-edge-signin-form" in attrs:
            self.form = {"formhash": "", "controls": []}
            self.forms.append(self.form)
        elif self.form is not None:
            field_type = (attrs.get("type") or "").lower()
            if tag == "input" and attrs.get("name") == "formhash":
                self.form["formhash"] = attrs.get("value") or ""
            elif tag == "button" or (tag == "input" and field_type in {"submit", "button", "image"}):
                classes = (attrs.get("class") or "").split()
                control = {
                    "disabled": "disabled" in attrs or "is-done" in classes,
                    "name": attrs.get("name"),
                    "value": attrs.get("value") or "",
                    "text": [],
                }
                self.form["controls"].append(control)
                if tag == "button":
                    self.button = control

    def handle_endtag(self, tag):
        if tag == self.ignored_tag:
            self.ignored_tag = None
        if tag in {"form", "button"}:
            self.button = None
        if tag == "form":
            self.form = None

    def handle_data(self, data):
        if self.ignored_tag is None:
            self.page_text.append(data.strip())
            if self.button is not None:
                self.button["text"].append(data)


def signed_label(text):
    return text.strip().rstrip("。！!") in {"今日已签到", "今天已签到"}


def signin_control(control):
    return control["name"] == "signsubmit" or any(
        "签到" in label for label in (control["value"], "".join(control["text"]))
    )


def parse_page(page: str) -> SigninPage:
    uid = re.search(r"""\bdiscuz_uid\s*=\s*['"]?(\d+)""", page)
    if uid is None:
        uid = re.search(r'window\.edgeReadConfig\s*=\s*\{[^}]*?"uid"\s*:\s*(\d+)', page)
    if uid is None or not uid.group(1).lstrip("0"):
        raise TaskError(2, "论坛未确认登录状态，请重新登录后更新 Cookie")

    parser = SigninParser()
    parser.feed(page)
    parser.close()
    streak = re.search(r"已连续\s*<b>([0-9]+)</b>\s*天", page)
    state, formhash = "unknown", ""
    if parser.forms:
        form = max(parser.forms, key=lambda item: (
            any(signin_control(control) for control in item["controls"]),
            bool(item["formhash"]),
        ))
        controls = [control for control in form["controls"] if signin_control(control)]
        reported_signed = [
            control for control in controls
            if signed_label(control["value"]) or signed_label("".join(control["text"]))
        ]
        if any(control["disabled"] for control in reported_signed):
            state = "signed"
        elif not reported_signed and any(not control["disabled"] for control in controls):
            state = "unsigned"
        formhash = form["formhash"]
    elif any(signed_label(line) for line in parser.page_text):
        state = "signed"

    if not formhash:
        match = re.search(r'"formhash"\s*:\s*"([^"]+)"', page)
        formhash = match.group(1) if match else ""
    if not formhash or any(ord(char) < 32 or ord(char) == 127 for char in formhash):
        formhash = ""
    return SigninPage(uid.group(1), state, formhash, streak.group(1) if streak else "")


def classify_submission(raw: str) -> tuple[str, str]:
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError):
        result = None
    if isinstance(result, dict):
        if result.get("ok") is True:
            return "success", "签到成功"
        messages = [result.get("message")]
        if isinstance(result.get("notes"), list):
            messages.extend(result["notes"])
        if result.get("ok") is False and any(
            isinstance(message, str) and ALREADY_TEXT.match(message.strip()) for message in messages
        ):
            return "already_complete", "服务端确认今日已签到"
    elif result is None:
        match = re.search(
            r'class=["\'][^"\']*\bedge-message__body\b[^"\']*["\'][^>]*>(.*?)</div>',
            raw, re.S,
        )
        if match:
            parser = SigninParser()
            parser.feed(match.group(1))
            message = " ".join(filter(None, parser.page_text))
            if ALREADY_TEXT.match(message):
                return "already_complete", "服务端确认今日已签到"
            if re.match(r"^签到成功(?=$|[\s。！!，,：:；;])", message):
                return "success", "签到成功"
    raise TaskError(1, "签到响应未确认成功")


def stage(number: int, outcome: Outcome) -> None:
    icon, label = LABELS[outcome.status]
    print(f"[{dt.datetime.now():%H:%M:%S}] {number}. {icon} {TASKS[number - 1]} · "
          f"{label}：{outcome.detail}（{outcome.elapsed:.2f} 秒）")


def run_account(account, offline_mode, check_only, no_proxy, headers) -> tuple[Outcome, Outcome]:
    started = time.monotonic()
    if isinstance(account, TaskError):
        query = Outcome("failed", str(account), exit_code=account.code)
        submit = Outcome("skipped", "配置无效")
    elif offline_mode:
        query = Outcome("skipped", f"{offline_mode}，账号配置校验通过")
        submit = Outcome("skipped", f"{offline_mode}，未提交签到")
    else:
        try:
            opener = build_opener(account, no_proxy)
            page = parse_page(fetch(opener, headers))
            print(f"[{dt.datetime.now():%H:%M:%S}] 公开 UID：{page.uid}")
            if page.state == "unknown":
                raise TaskError(1, "未识别到签到状态，签到未提交")
            state = "今日已签到" if page.state == "signed" else "今日尚未签到"
            streak = f"；查询时连续签到 {page.streak} 天" if page.streak else ""
            query = Outcome("success", state + streak)
        except TaskError as error:
            query = Outcome("failed", str(error), exit_code=error.code)
        except Exception:
            query = Outcome("failed", "查询签到状态出现未预期的错误", exit_code=1)
        query.elapsed = time.monotonic() - started
        stage(1, query)
        started = time.monotonic()
        if query.status == "failed":
            submit = Outcome("skipped", "查询未成功")
        elif check_only:
            submit = Outcome("skipped", "只读检查模式")
        elif page.state == "signed":
            submit = Outcome("already_complete", "今日已签到，未重复提交")
        elif not page.formhash:
            submit = Outcome("failed", "未取得当次表单校验值，签到未提交", exit_code=1)
        else:
            try:
                status, detail = classify_submission(fetch(opener, headers, page.formhash))
                submit = Outcome(status, detail)
            except TaskError as error:
                submit = Outcome("failed", str(error), exit_code=error.code)
            except Exception:
                submit = Outcome("failed", "提交签到出现未预期的错误", exit_code=1)
        submit.elapsed = time.monotonic() - started
        stage(2, submit)
        return query, submit

    query.elapsed = time.monotonic() - started
    stage(1, query)
    stage(2, submit)
    return query, submit


def counts(statuses) -> dict[str, int]:
    result = dict.fromkeys(LABELS, 0)
    for status in statuses:
        result[status] += 1
    return result


def account_status(outcomes) -> str:
    statuses = {outcome.status for outcome in outcomes}
    for status in ("failed", "already_complete", "success", "skipped"):
        if status in statuses:
            return status
    return "skipped"


def statistics(title, totals) -> None:
    print(f"{title} · 总数：{sum(totals.values())}")
    for status, (icon, label) in LABELS.items():
        print(f"{icon} {label}：{totals[status]}")


def describe_counts(totals) -> str:
    return "，".join(f"{label} {totals[status]}" for status, (_, label) in LABELS.items())


def notification_body(account_counts, details, results, config_error, footer) -> str:
    lines = [f"账号统计 · 总数：{sum(account_counts.values())}，{describe_counts(account_counts)}"]
    if config_error:
        lines.append(f"配置说明：{config_error}")
    for index, name in enumerate(TASKS):
        lines.append(f"{name}：{describe_counts(details[name])}")
        for number, outcomes in enumerate(results, 1):
            outcome = outcomes[index]
            lines.append(f"账号 {number} · {LABELS[outcome.status][1]}：{outcome.detail}")
    return "\n".join([*lines, footer])


def is_listed() -> bool:
    if os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower() not in ENABLED | {"auto"}:
        return False
    selectors = re.split(r"[,;\s]+", os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    script = Path(__file__).resolve()
    relative_names = {script.name, CATALOG_ID}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if script.is_relative_to(root):
            relative_names.add(script.relative_to(root).as_posix())
    return any(
        selector in relative_names or fnmatch.fnmatchcase(script.name, selector)
        for selector in selectors if selector
    )


def discover_notifier():
    qlapi = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    if qlapi is None:
        try:
            qlapi = importlib.import_module("QLAPI")
        except ModuleNotFoundError as error:
            if error.name != "QLAPI":
                raise
    system_notify = getattr(qlapi, "systemNotify", None)
    if callable(system_notify):
        return system_notify

    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
    else:
        sender = getattr(module, "send", None)
        if callable(sender):
            return sender

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    explicit_directory = os.environ.get("QINGLONG_NOTIFY_DIR")
    if explicit_directory:
        directories.insert(0, Path(explicit_directory).expanduser())
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_qinglong_notify_adapter", path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
    return None


def notify(body: str, offline: bool) -> str:
    if offline:
        return "未发送（离线运行）"
    try:
        if not is_listed():
            return "未启用（通知开关或脚本名单）"
        # 第三方通知实现的输出可能包含配置或接口响应。
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                sender = discover_notifier()
                if sender is None:
                    return "未发送（通知渠道不可用）"
                reply = sender(TITLE, body)
                if reply is False or (
                    isinstance(reply, dict) and "code" in reply
                    and reply["code"] not in (0, "0", 200, "200")
                ):
                    return "发送失败"
    except (Exception, SystemExit):
        return "发送失败"
    return "已发送"


def parse_args():
    parser = Arguments(description=TITLE, add_help=False, allow_abbrev=False)
    parser.add_argument("-h", "--help", action="store_true", help="显示帮助")
    parser.add_argument("--cookie", help="覆盖账号环境变量，请优先使用环境变量")
    parser.add_argument("--ua", help="覆盖 User-Agent")
    parser.add_argument("--from-curl", metavar="命令或文件", help="从签到页的 cURL 快照读取本次凭据")
    parser.add_argument("--import-only", action="store_true", help="离线校验 cURL 快照")
    parser.add_argument("--check", action="store_true", help="查询签到状态，不提交签到")
    parser.add_argument("--no-proxy", action="store_true", help="忽略系统代理")
    parser.add_argument("--force", action="store_true", help="兼容旧用法，每次均查询论坛状态")
    args = parser.parse_args()
    return parser, args


def main() -> int:
    started = time.monotonic()
    dry_run = False
    offline = any(arg in {"--import-only", "-h", "--help"} for arg in sys.argv[1:])
    now = dt.datetime.now()
    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{now:%Y-%m-%d %H:%M:%S}")

    mode = "正式运行"
    config_error = ""
    accounts, results = [], []
    exit_code = 0
    try:
        try:
            dry_run = env_switch("YWHACK_DRY_RUN")
        except TaskError:
            offline = True
            mode = "离线校验"
            raise
        if dry_run:
            offline = True
            mode = "断网预演"
        parser, args = parse_args()
        if args.help:
            if not dry_run:
                mode = "查看帮助"
            parser.print_help()
        else:
            if args.import_only and not dry_run:
                mode = "离线校验"
            check_only = env_switch("YWHACK_CHECK") or args.check
            if check_only and not offline:
                mode = "只读检查"
            no_proxy = env_switch("YWHACK_NO_PROXY") or args.no_proxy
            if args.import_only and not args.from_curl:
                raise TaskError(2, "--import-only 需要同时指定 --from-curl")
            if args.from_curl and args.cookie is not None:
                raise TaskError(2, "--from-curl 和 --cookie 各自指定本次账号，请选择其中一个")
            imported = {}
            if args.from_curl:
                raw, imported = read_curl(args.from_curl)
            else:
                raw = args.cookie if args.cookie is not None else os.environ.get("YWHACK_COOKIE", "")
            headers = request_headers(args, imported)
            accounts = collect_accounts(raw)
            if not accounts:
                raise TaskError(2, "请配置 YWHACK_COOKIE，每行填写一个账号的登录 Cookie")
            if all(isinstance(account, TaskError) for account in accounts):
                config_error = "所有账号的 Cookie 配置均无效"
    except TaskError as error:
        config_error, exit_code = str(error), error.code

    print(f"运行模式：{mode}")
    total = len(accounts)
    print(f"账号数量：{total}")
    if config_error:
        print(f"[{dt.datetime.now():%H:%M:%S}] 0. ❌ 配置说明：{config_error}（"
              f"{time.monotonic() - started:.2f} 秒）")

    for number, account in enumerate(accounts, 1):
        account_started = time.monotonic()
        print(f"==== 账号 {number}/{total} 开始 ====")
        outcomes = run_account(account, mode if offline else "", check_only, no_proxy, headers)
        results.append(outcomes)
        exit_code = max(exit_code, *(outcome.exit_code for outcome in outcomes))
        print(f"==== 账号 {number}/{total} 完成 ====")
        account_tasks = counts(outcome.status for outcome in outcomes)
        print(f"账号任务数：{len(TASKS)}，{describe_counts(account_tasks)}"
              f"（{time.monotonic() - account_started:.2f} 秒）")
        if number % 10 == 0 or number == total:
            print(f"[{dt.datetime.now():%H:%M:%S}] 📈 账号进度：{number}/{total}（{number / total:.0%}）")

    details = {
        name: counts(outcomes[index].status for outcomes in results)
        for index, name in enumerate(TASKS)
    }
    account_counts = counts(account_status(outcomes) for outcomes in results)
    task_counts = {status: sum(values[status] for values in details.values()) for status in LABELS}
    if config_error:
        status, final = "configuration-error", "配置错误"
    elif exit_code:
        partial = account_counts["failed"] < total
        status, final = ("partial-failure", "部分失败") if partial else ("failure", "执行失败")
    elif dry_run:
        status, final = "dry-run", "断网预演"
    elif offline:
        status, final = "skipped", mode
    else:
        status, final = "success", "业务已验证"

    try:
        footer, _ = random_text(dry_run=offline)
        footer.encode(sys.stdout.encoding or "utf-8")
    except Exception:
        footer, _ = random_text(dry_run=True)
    body = notification_body(account_counts, details, results, config_error, footer)
    delivery = notify(body, offline)
    print("📊 === 汇总统计 ===")
    statistics("任务统计", task_counts)
    statistics("账号统计", account_counts)
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间：{dt.datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"最终状态：{'断网预演' if dry_run else final}")
    print(f"通知状态：{delivery}")
    print("TASK_SUMMARY=" + json.dumps({
        "status": status, "exit_code": exit_code, "dry_run": dry_run, "accounts": total,
        **account_counts, "task_details": details, "notification": delivery,
    }, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
