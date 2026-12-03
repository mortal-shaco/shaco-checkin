#!/usr/bin/env python3
# name: 表极客每日签到
# cron: 28 11 * * *
# SPDX-License-Identifier: Apache-2.0
# https://www.apache.org/licenses/LICENSE-2.0
# Upstream: huangda58/watchgeek-auto-sign, main.py
# https://github.com/huangda58/watchgeek-auto-sign
# 已改造为独立青龙任务，增加多账号、断网预演和业务结果核验。

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import contextlib
import html.parser
import http.client
import http.cookiejar
import importlib
import importlib.util
import io
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path


TITLE = "表极客每日签到"
CATALOG_ID = "3dbb96007bc43e55"
ACCOUNTS_ENV = "WATCHGEEK_ACCOUNTS"
DRY_RUN_ENV = "WATCHGEEK_DRY_RUN"
HOST = "auth.watchgeek.cn"
LOGIN_URL = f"https://{HOST}/login.php"
SIGNIN_URL = f"https://{HOST}/signin.php"
TIMEOUT = 15
MAX_RESPONSE_BYTES = 256 * 1024
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
STAGES = ("配置检查", "登录", "签到")

# 仅接受明确的业务结果。上游未提供可据以判断的数字业务码。
MESSAGE_END = r"[\s！!。、.]*"
LOGIN_OK = re.compile(r"^(?:(?:您|用户)已|已)?(?:登录|登陆|登入)成功" + MESSAGE_END)
SIGNIN_OK = re.compile(r"^(?:恭喜(?:您|你)[，,\s]*)?(?:今日|今天)?签到成功" + MESSAGE_END)
SIGNED_IN = re.compile(
    r"^(?:您|你)?(?:今日|今天)?(?:(?:已经|已)签到(?:过)?(?:了)?|签到已完成)" + MESSAGE_END
)
ALERT = re.compile(r"^\s*(?:window\.)?alert\(\s*(['\"])([^'\"\\\r\n]+)\1\s*\)\s*;?\s*$")
PHONE = re.compile(r"(?<![0-9])(?:\+?86[ -]?)?1[3-9][0-9]{9}(?![0-9])")
SENSITIVE_LABEL = re.compile(
    r"\b(?:cookie|token|password|phpsessid|session(?:id)?|signature|device[_ -]?id)\s*[:=]",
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
    """错误消息仅使用本地生成的脱敏说明。"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        # 让上层处理并关闭跳转响应，避免从其他页面判断业务结果。
        return None


def new_session():
    jar = http.cookiejar.CookieJar()
    jar.set_cookie(http.cookiejar.Cookie(
        version=0, name="PHPSESSID", value=secrets.token_hex(16), port=None,
        port_specified=False, domain=HOST, domain_specified=False, domain_initial_dot=False,
        path="/", path_specified=True, secure=True, expires=None, discard=True,
        comment=None, comment_url=None, rest={},
    ))
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect()), jar


def post_form(session, url, fields):
    request = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode("ascii"), method="POST")
    try:
        with session.open(request, timeout=TIMEOUT) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"服务返回 HTTP {response.status}")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            charset = response.headers.get_content_charset()
    except urllib.error.HTTPError as exc:
        exc.close()
        if 300 <= exc.code < 400:
            raise TaskError(f"服务返回 HTTP {exc.code} 跳转，无法确认业务结果") from None
        raise TaskError(f"服务返回 HTTP {exc.code}") from None
    except (TimeoutError, urllib.error.URLError, OSError, http.client.HTTPException):
        raise TaskError("请求失败或超时") from None
    if len(body) > MAX_RESPONSE_BYTES:
        raise TaskError("服务响应超过读取上限")
    for encoding in dict.fromkeys((charset, "utf-8-sig", "gb18030")):
        if encoding:
            try:
                return body.decode(encoding).lstrip("\ufeff")
            except (LookupError, UnicodeError):
                continue
    raise TaskError("服务响应编码无法识别")


class ResponsePage(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.visible = []
        self.scripts = []
        self.script = None
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"head", "style", "template", "noscript"} or "hidden" in attributes:
            self.hidden.append(tag)
        elif tag == "script":
            if (all(hidden_tag == "head" for hidden_tag in self.hidden)
                    and "src" not in attributes and attributes.get("type", "") in {"", "text/javascript"}):
                self.script = []
            self.hidden.append(tag)
        elif tag in {"div", "p", "br", "section", "li"} and not self.hidden:
            self.visible.append(" ")

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            match = ALERT.fullmatch("".join(self.script))
            if match:
                self.scripts.append(match[2])
            self.script = None
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()
        elif tag in {"div", "p", "section", "li"} and not self.hidden:
            self.visible.append(" ")

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        elif not self.hidden:
            self.visible.append(data)


def response_message(payload):
    payload = payload.strip()
    if payload.startswith(("{", "[")):
        try:
            data = json.loads(payload)
        except (ValueError, RecursionError):
            raise TaskError("服务响应的结构无法识别") from None
        if isinstance(data, dict):
            messages = {data[key].strip() for key in ("message", "msg") if isinstance(data.get(key), str)}
            message = messages.pop() if len(messages) == 1 else ""
            allowed = data.get("success", True) is True and not data.get("error") and not any(
                re.fullmatch(r"[45][0-9]{2}", str(data.get(key))) for key in ("code", "status")
            )
            identity = data.get("data")
            return message, allowed, [identity, data] if isinstance(identity, dict) else [data]
        return "", False, []
    if payload.startswith("<"):
        page = ResponsePage()
        page.feed(payload)
        page.close()
        visible = " ".join("".join(page.visible).split())
        messages = {message.strip() for message in page.scripts if message.strip()}
        if visible:
            messages.add(visible)
        return (messages.pop(), True, []) if len(messages) == 1 else ("", False, [])
    return payload, True, []


def account_identity(fields, secrets_to_hide):
    for record in fields:
        for key in ("nickname", "username", "displayName", "display_name", "publicUid", "public_uid"):
            value = record.get(key)
            if type(value) is int and key in {"publicUid", "public_uid"}:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or len(value) > 100:
                continue
            if (value.isprintable() and not any(secret in value for secret in secrets_to_hide)
                    and not PHONE.search(re.sub(r"[\s-]", "", value))
                    and not SENSITIVE_LABEL.search(value)):
                return value
    return None


def show(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}")


def stage(counts, number, action):
    name = STAGES[number - 1]
    show(f"阶段 {number}/{len(STAGES)} {name} 开始")
    started = time.monotonic()
    try:
        outcome, detail = action()
    except TaskError as exc:
        outcome, detail = "failure", str(exc)
    except Exception:
        outcome, detail = "failure", "步骤发生异常，已停止此步骤"
    counts[outcome] += 1
    show(f"{ICONS[outcome]} 阶段 {number}/{len(STAGES)} {name} · {detail} · {time.monotonic() - started:.2f} 秒")
    return outcome


def process_account(number, line, dry_run):
    started = time.monotonic()
    counts = Counter()
    print(f"\n-------------------- 账号 {number} --------------------")
    username, separator, password = line.partition("|")
    username = username.strip()
    configured = bool(username and separator and password)
    session = cookies = None
    identity = None
    secrets_to_hide = {password}

    def check_configuration():
        if not configured:
            raise TaskError(f"{ACCOUNTS_ENV} 每行须填写账号、竖线和密码")
        return "success", "账号和密码字段齐全"

    def login():
        nonlocal session, cookies, identity
        session, cookies = new_session()
        secrets_to_hide.update(cookie.value for cookie in cookies if cookie.value)
        message, allowed, fields = response_message(post_form(
            session, LOGIN_URL, {"username_or_qq": username, "password": password},
        ))
        if not allowed or not LOGIN_OK.fullmatch(message):
            raise TaskError("服务未明确确认登录成功")
        secrets_to_hide.update(cookie.value for cookie in cookies if cookie.value)
        identity = account_identity(fields, secrets_to_hide)
        if identity is not None:
            show(f"官方账号身份 · {identity}")
        return "success", "服务已确认登录成功"

    def sign_in():
        message, allowed, fields = response_message(post_form(session, SIGNIN_URL, {"signin": "签到"}))
        if allowed and SIGNED_IN.fullmatch(message):
            outcome, detail = "alreadyComplete", "服务确认今日已签到"
        elif allowed and SIGNIN_OK.fullmatch(message):
            outcome, detail = "success", "服务确认签到成功"
        else:
            raise TaskError("服务未明确确认签到成功或今日已签到")
        secrets_to_hide.update(cookie.value for cookie in cookies if cookie.value)
        current_identity = account_identity(fields, secrets_to_hide)
        if current_identity is not None and current_identity != identity:
            show(f"官方账号身份 · {current_identity}")
        return outcome, detail

    stage(counts, 1, check_configuration)
    if not configured:
        skip_reason = "账号配置无效，已跳过"
    elif dry_run:
        skip_reason = "预演跳过网络请求"
    else:
        skip_reason = None

    if skip_reason:
        stage(counts, 2, lambda: ("skipped", skip_reason))
        stage(counts, 3, lambda: ("skipped", skip_reason))
    elif stage(counts, 2, login) == "success":
        stage(counts, 3, sign_in)
    else:
        stage(counts, 3, lambda: ("skipped", "登录未确认，已跳过"))

    show(f"账号 {number} 统计 · {format_steps(counts)} · 耗时 {time.monotonic() - started:.2f} 秒")
    return configured, counts


def format_steps(counts):
    return (f"总任务 {sum(counts.values())} · 成功 {counts['success']} · 已完成 {counts['alreadyComplete']}"
            f" · 跳过 {counts['skipped']} · 失败 {counts['failure']}")


def notification_selected():
    mode = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in DISABLED or mode not in ENABLED | {"", "auto"}:
        return False
    selectors = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    path = Path(__file__).absolute()
    relative = None
    if "scripts" in path.parts:
        relative = "/".join(path.parts[path.parts.index("scripts") + 1:])
    return any(
        selector in {"*", CATALOG_ID, relative} or fnmatchcase(path.name, selector)
        for selector in re.split(r"[,;\s]+", selectors.strip()) if selector
    )


def notify(status, total, success, failed, dry_run, *, _ql_footer=""):
    selected = notification_selected()
    if dry_run:
        return ("dry-run", "预演已跳过通知发送" if selected else "预演按通知配置不发送")
    if not selected:
        return "disabled", "通知配置未启用本任务"
    body = (f"状态 {status}\n账号总数 {total}，成功 {success}，失败 {failed}。" + ("\n" + _ql_footer if _ql_footer else ""))
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ql_send = getattr(globals().get("QLAPI"), "systemNotify", None)
            if callable(ql_send):
                result = ql_send(TITLE, body)
            else:
                sender = find_notify()
                if sender is None:
                    return "unavailable", "未找到青龙通知组件"
                result = sender(TITLE, body)
            if result is False:
                return "failure", "青龙通知组件报告发送失败"
    except (Exception, SystemExit):
        return "failure", "青龙通知调用失败"
    return "sent", "青龙通知组件调用完成"


def find_notify():
    try:
        module = importlib.import_module("notify")
    except ModuleNotFoundError as exc:
        if exc.name != "notify":
            raise
    else:
        send = getattr(module, "send", None)
        if callable(send):
            return send

    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured_dir = os.environ.get("QINGLONG_NOTIFY_DIR")
    if configured_dir:
        directories.insert(0, Path(configured_dir))
    for directory in directories:
        path = directory / "notify.py"
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
        if spec is not None and spec.loader is not None:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
    return None


def main():
    start = datetime.now().astimezone()
    started = time.monotonic()
    dry_run_value = os.environ.get(DRY_RUN_ENV, "").strip().lower()
    dry_run = dry_run_value in ENABLED
    invalid_mode = dry_run_value not in ENABLED | DISABLED | {""}
    unexpected_arguments = len(sys.argv) > 1
    lines = [line.rstrip("\r") for line in os.environ.get(ACCOUNTS_ENV, "").split("\n") if line.strip()]
    total = len(lines)
    print(f"==================== {TITLE} ====================")
    show(f"开始时间 {start:%Y-%m-%d %H:%M:%S %z}")
    invalid_configuration = invalid_mode or unexpected_arguments
    mode_display = "配置无效" if invalid_configuration else ("断网预演" if dry_run else "实跑")
    show(f"运行模式 · {mode_display} · 账号总数 {total}")

    stats = Counter()
    successes = configured = 0
    if invalid_configuration or not lines:
        def missing_configuration():
            if invalid_mode:
                raise TaskError(f"{DRY_RUN_ENV} 取值无效")
            if unexpected_arguments:
                raise TaskError(f"本任务通过环境变量配置，预演请设置 {DRY_RUN_ENV}=1")
            raise TaskError(f"请配置 {ACCOUNTS_ENV}")

        stage(stats, 1, missing_configuration)
    else:
        for number, line in enumerate(lines, 1):
            account_configured, counts = process_account(number, line, dry_run)
            configured += account_configured
            successes += counts["failure"] == 0
            stats.update(counts)

    failures = total - successes
    if not configured:
        status, status_display, exit_code = "configuration-error", "配置错误", 2
    elif not failures:
        status, status_display, exit_code = ("dry-run", "预演通过", 0) if dry_run else ("success", "成功", 0)
    elif successes:
        status, status_display, exit_code = "partial-failure", "部分失败", 1
    else:
        status, status_display, exit_code = "failure", "失败", 1

    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    if invalid_configuration:
        notification, notification_detail = "skipped", "启动参数无效，已跳过通知发送"
    else:
        notification, notification_detail = notify(status_display, total, successes, failures, dry_run, _ql_footer=_ql_run_footer)
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - started, 2)
    print("\n-------------------- 任务统计 --------------------")
    show(f"账号总数 {total} · 成功 {successes} · 失败 {failures}")
    show(f"子任务统计 · {format_steps(stats)} · 总耗时 {elapsed:.2f} 秒")
    notification_icon = {"sent": "✅", "failure": "⚠️", "unavailable": "⚠️"}.get(notification, "⏭️")
    show(f"{notification_icon} 通知状态 · {notification_detail}")
    show(f"完成时间 {finished:%Y-%m-%d %H:%M:%S %z} · 最终状态 {status_display}")
    if exit_code == 0:
        if dry_run:
            print("【预演结果】配置验证通过，未发送网络请求。")
        else:
            print("【实跑结果】所有账号今日签到状态已确认。")
    summary = {
        "status": status, "mode": "invalid" if invalid_configuration else ("dry-run" if dry_run else "live"),
        "accounts": {"total": total, "success": successes, "failure": failures},
        "steps": {"total": sum(stats.values()), **{key: stats[key] for key in ICONS}},
        "startedAt": start.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
        "durationSeconds": elapsed, "notification": notification, "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
