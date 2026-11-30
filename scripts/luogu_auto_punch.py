#!/usr/bin/env python3
# name: 洛谷每日打卡
# cron: 27 11 * * *
# SPDX-License-Identifier: MIT
# 上游：Vectg/Luogu-Sign，luogu-auto-punch.py
# https://github.com/Vectg/Luogu-Sign/tree/817c7eace818b9b9ff3409b5e4bb4de86016775c
"""在青龙设置 LUOGU_COOKIE，每行粘贴一个已登录洛谷账号的完整 Cookie。

登录 www.luogu.com.cn 后，在开发者工具的网络面板刷新首页，复制该站请求的
Cookie 请求头值。LUOGU_DRY_RUN=1 仅检查配置，按账号预演并生成脱敏通知摘要。
兼容旧变量 COOKIE_0、COOKIE_1 等及 COOKIE。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
import fnmatch
import http.client
import importlib
import importlib.util
import inspect
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from html.parser import HTMLParser
from http.cookiejar import Cookie, CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)


NAME = "洛谷每日打卡"
CATALOG_ID = "8defabeea1bc6845"
HOST = "www.luogu.com.cn"
HOME = f"https://{HOST}"
PUNCH = HOME + "/index/ajax_punch"
TIMEOUT = 20
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
NUMBERED_COOKIE = re.compile(r"COOKIE_([0-9]+)\Z")
COOKIE_NAME = re.compile(r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+")
COOKIE_OCTETS = r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*"
COOKIE_VALUE = re.compile(rf'(?:{COOKIE_OCTETS}|"{COOKIE_OCTETS}")')
QINGLONG_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
LOGIN_MESSAGES = ("会话超时", "请先登录", "未登录", "请登录", "会话已过期")
ALREADY_MESSAGES = ("今天已经打卡", "今日已打卡", "已经打卡", "已经签到", "今日已签到")


class TaskError(Exception):
    def __init__(self, code, message, exit_code=1):
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


class RejectRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HomePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.csrf = None
        self.context = []
        self.read_context = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "csrf-token":
            self.csrf = attrs.get("content")
        if tag == "script" and attrs.get("id") == "lentille-context":
            self.read_context = True

    def handle_data(self, data):
        if self.read_context:
            self.context.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.read_context = False


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def elapsed(start):
    return time.monotonic() - start


def collect_accounts():
    canonical = os.getenv("LUOGU_COOKIE", "")
    lines = [line.strip() for line in canonical.splitlines() if line.strip()]
    if lines:
        return list(enumerate(lines, 1))

    numbered = {}
    for key, value in os.environ.items():
        match = NUMBERED_COOKIE.fullmatch(key)
        if match and value.strip():
            numbered[int(match[1])] = value.strip()
    if numbered:
        return sorted(numbered.items())

    legacy = os.getenv("COOKIE", "")
    lines = [line.strip() for line in legacy.splitlines() if line.strip()]
    return list(enumerate(lines, 1))


def parse_cookies(raw):
    cookies = {}
    for field in raw.split(";"):
        field = field.strip(" \t")
        if not field:
            continue
        name, delimiter, value = field.partition("=")
        name, value = name.strip(" \t"), value.strip(" \t")
        if not delimiter or not COOKIE_NAME.fullmatch(name) or not COOKIE_VALUE.fullmatch(value):
            raise TaskError("INVALID_COOKIE", "Cookie 格式无效，请复制洛谷请求的完整 Cookie 请求头值", 2)
        cookies[name] = value
    if not any(value.strip('"') for value in cookies.values()):
        raise TaskError("INVALID_COOKIE", "Cookie 缺少有效值", 2)
    return cookies


def make_opener(cookies):
    jar = CookieJar()
    for name, value in cookies.items():
        jar.set_cookie(Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=HOST, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=True, expires=None,
            discard=True, comment=None, comment_url=None, rest={}, rfc2109=False,
        ))
    return build_opener(ProxyHandler({}), RejectRedirect(), HTTPCookieProcessor(jar))


def is_challenge(body):
    managed = (b"Just a moment", b"challenge-platform", b"__cf_chl_")
    lightweight = (b"C3VK", b"window.open", b"cookie=")
    return any(marker in body for marker in managed) or all(marker in body for marker in lightweight)


def request(opener, url, method, headers, max_bytes):
    req = Request(url, method=method, headers={"Accept-Language": "zh-CN,zh;q=0.9", **headers})
    try:
        response = opener.open(req, timeout=TIMEOUT)
    except HTTPError as error:
        response = error
    with response:
        if response.headers.get("cf-mitigated", "").lower() == "challenge":
            raise TaskError("CDN_CHALLENGE", "洛谷返回网页人机校验，本次账号任务中止")
        body = response.read(max_bytes + 1)
        status = response.getcode()
    if not body.lstrip().startswith((b"{", b"[")) and is_challenge(body):
        raise TaskError("CDN_CHALLENGE", "洛谷返回网页人机校验，本次账号任务中止")
    if status == 401:
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    if 300 <= status < 400:
        raise TaskError("UNEXPECTED_REDIRECT", f"洛谷返回意外重定向（HTTP {status}）")
    if not 200 <= status < 300:
        raise TaskError("HTTP_ERROR", f"洛谷请求失败（HTTP {status}）")
    if len(body) > max_bytes:
        raise TaskError("RESPONSE_TOO_LARGE", "洛谷响应超出读取上限")
    return body


def fetch_home(opener, label):
    for attempt in range(1, 4):
        try:
            return request(opener, HOME + "/", "GET", {"Accept": "text/html"}, 4 * 1024 * 1024)
        except (URLError, OSError, http.client.HTTPException):
            if attempt == 3:
                raise TaskError("NETWORK_ERROR", "读取洛谷首页失败，已达到重试上限") from None
            log(f"{label} ⚠️ 首页第 {attempt} 次请求遇到网络错误，等待后重试")
            time.sleep(2 * attempt)


def decode_home(body):
    page = HomePage()
    try:
        page.feed(body.decode("utf-8-sig", errors="replace"))
        page.close()
    except (AssertionError, ValueError):
        raise TaskError("INVALID_HOME", "无法解析洛谷首页") from None
    if not page.csrf or not re.fullmatch(r"[!-~]{1,512}", page.csrf):
        raise TaskError("NO_CSRF_TOKEN", "首页缺少可用于打卡的会话校验字段")
    try:
        context = json.loads("".join(page.context))
    except (ValueError, RecursionError):
        context = None
    return page.csrf, context


def public_identity(payload, cookies, csrf):
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    containers = [payload, data]
    for container in (payload, data):
        if isinstance(container, dict):
            containers.extend(container.get(key) for key in ("currentUser", "user"))
    secrets = {value.strip('"') for key, value in cookies.items() if key != "_uid"}
    secrets.add(csrf)
    names = ("nickname", "username", "userName", "displayName")
    for index, container in enumerate(containers):
        if not isinstance(container, dict):
            continue
        fields = (*names, "publicUid", "uid") if index < 2 else (*names, "name", "publicUid", "uid", "id")
        for key in fields:
            value = container.get(key)
            if type(value) not in (str, int):
                continue
            value = str(value)
            if not 0 < len(value) <= 120 or not value.strip() or not value.isprintable():
                continue
            if re.fullmatch(r"(?:\+?86[\s-]?)?1[3-9][0-9]{9}", value):
                continue
            if value in secrets or any(len(secret) >= 8 and secret in value for secret in secrets):
                continue
            return value
    return None


def check_in(opener, csrf):
    try:
        body = request(opener, PUNCH, "POST", {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Origin": HOME,
            "Referer": HOME + "/",
            "X-CSRF-Token": csrf,
            "X-Requested-With": "XMLHttpRequest",
        }, 128 * 1024)
    except (URLError, OSError, http.client.HTTPException):
        raise TaskError("POST_UNCONFIRMED", "打卡请求遇到网络错误，无法确认结果，未重复提交") from None

    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        raise TaskError("INVALID_JSON", "打卡接口未返回有效 JSON，无法确认结果") from None
    if not isinstance(payload, dict):
        raise TaskError("INVALID_RESPONSE", "打卡接口响应结构无效")
    message = payload.get("message")
    if not isinstance(message, str):
        message = payload.get("data")
    message = message if isinstance(message, str) else ""
    code = payload.get("code")
    if code is None:
        code = payload.get("status")
    if code in (401, "401") or any(word in message for word in LOGIN_MESSAGES):
        raise TaskError("LOGIN_REQUIRED", "登录会话无效，请重新获取 Cookie", 3)
    if not (type(code) is int and code == 200) or payload.get("success") is False:
        raise TaskError("BUSINESS_NOT_CONFIRMED", "洛谷未返回已知的打卡成功业务码")
    state = "alreadyComplete" if any(word in message for word in ALREADY_MESSAGES) else "success"
    return state, payload


def run_account(number, raw_cookie, dry_run):
    label = f"账号 {number}"
    started = time.monotonic()
    stages = (
        ("validate_cookie", "检查凭据"), ("fetch_homepage", "读取洛谷首页"),
        ("extract_csrf", "提取会话校验字段"), ("punch", "提交并核验打卡"),
    )

    def step(index, action, success_text):
        nonlocal current_stage
        current_stage, title = stages[index - 1]
        prefix = f"{label} 阶段 {index}/4 {title}"
        begin = time.monotonic()
        log(f"{prefix} · 开始")
        try:
            result = action()
        except TaskError as error:
            log(f"{prefix} · ❌ {error} · 耗时 {elapsed(begin):.2f} 秒")
            raise
        log(f"{prefix} · ✅ {success_text} · 耗时 {elapsed(begin):.2f} 秒")
        return result

    log(f"---------- {label} ----------")
    current_stage = "validate_cookie"
    exit_code = 0
    try:
        cookies = step(1, lambda: parse_cookies(raw_cookie), "凭据格式有效")
        if dry_run:
            for index, (_, title) in enumerate(stages[1:], 2):
                log(f"{label} 阶段 {index}/4 {title} · ⏭️ 离线预演跳过 · 耗时 0.00 秒")
            state = "skipped"
            machine = {"ok": True, "stage": "dry_run", "skipped": True}
            log(f"{label} RESULT: 预演通过")
        else:
            opener = make_opener(cookies)
            html = step(2, lambda: fetch_home(opener, label), "已读取首页")
            csrf, context = step(3, lambda: decode_home(html), "会话校验字段有效")
            home_identity = public_identity(context, cookies, csrf)
            if home_identity is not None:
                log(f"{label} · 洛谷身份 {home_identity}")
            state, payload = step(4, lambda: check_in(opener, csrf), "已核验业务成功码")
            identity = public_identity(payload, cookies, csrf)
            if identity is not None and identity != home_identity:
                log(f"{label} · 打卡响应身份 {identity}")
            machine = {"ok": True, "stage": "punch", "response": {"code": 200}}
            icon, message = ("☑️", "今日已打卡") if state == "alreadyComplete" else ("✅", "打卡成功")
            log(f"{label} {icon} RESULT: {message}")
    except TaskError as error:
        exit_code = error.exit_code
        state = "failed"
        machine = {"ok": False, "stage": current_stage, "error": f"{error.code}: {error}"}
        log(f"{label} ❌ PUNCH FAILED: {error.code}")
    print(json.dumps(machine, ensure_ascii=False), flush=True)
    log(f"{label} 统计 · 总任务 1 · 成功 {int(state == 'success')} · 已完成 {int(state == 'alreadyComplete')}"
        f" · 跳过 {int(state == 'skipped')} · 失败 {int(state == 'failed')} · 耗时 {elapsed(started):.2f} 秒")
    return state, exit_code


def selected_for_notification():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() or "auto"
    if switch not in ENABLED | {"auto"}:
        return False
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return True
    path = Path(__file__).absolute()
    relative_paths = {path.relative_to(root).as_posix() for root in QINGLONG_ROOTS if root in path.parents}
    for selector in re.split(r"[,;\s]+", selected.strip()):
        selector = selector.removeprefix("./")
        if selector in relative_paths or selector == CATALOG_ID or fnmatch.fnmatchcase(path.name, selector):
            return True
    return False


def find_notifier():
    qlapi = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(qlapi, "systemNotify", None)
    if callable(send):
        return send
    try:
        send = getattr(importlib.import_module("notify"), "send", None)
        if callable(send):
            return send
    except Exception:
        pass

    custom_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    folders = (Path(custom_dir), *QINGLONG_ROOTS) if custom_dir else QINGLONG_ROOTS
    for folder in folders:
        path = folder / "notify.py"
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_notify_local", path)
            module = importlib.util.module_from_spec(spec)
            sys.path.insert(0, str(folder))
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def notification_worker():
    send = find_notifier()
    if send is None:
        return 2
    result = send(NAME, sys.stdin.read(500))
    if inspect.isawaitable(result):
        result = asyncio.run(result)
    return int(result is False)


def notify_summary(body, dry_run):
    if not selected_for_notification():
        return "disabled", "已停用或未匹配通知名单"
    if dry_run:
        log(f"通知预演 · {body}")
        return "preview", "已生成离线通知预演"

    env = {key: value for key, value in os.environ.items()
           if key not in {"LUOGU_COOKIE", "COOKIE"} and not NUMBERED_COOKIE.fullmatch(key)}
    try:
        result = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).resolve()), "--qinglong-notify"],
            input=body, encoding="utf-8", env=env, timeout=30,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "failed", "通知进程启动失败或超时"
    if result.returncode == 0:
        return "dispatched", "已调用青龙通知入口"
    if result.returncode == 2:
        return "unavailable", "未找到可用的青龙通知入口"
    return "failed", "青龙通知入口执行失败"


def main():
    started = time.monotonic()
    started_at = datetime.now().astimezone()
    accounts = collect_accounts()
    dry_flag = os.getenv("LUOGU_DRY_RUN", "").strip().lower()
    bad_flag = bool(dry_flag and dry_flag not in ENABLED | DISABLED)
    dry_run = dry_flag in ENABLED
    mode = "invalid" if bad_flag else "dry-run" if dry_run else "live"
    mode_text = {"invalid": "配置错误", "dry-run": "离线预演", "live": "正式运行"}
    log(f"========== {NAME} ==========")
    log(f"开始时间 {started_at:%Y-%m-%d %H:%M:%S %z} · 模式 {mode_text[mode]} · 账号数 {len(accounts)}")
    log("阶段 0 配置检查 · 开始")

    totals = dict.fromkeys(("success", "alreadyComplete", "skipped", "failed"), 0)
    exit_code = 0
    if bad_flag or not accounts:
        if bad_flag:
            message = "LUOGU_DRY_RUN 取值无效，请使用 1 或 0"
        else:
            message = "请设置 LUOGU_COOKIE，每行配置一个账号"
        log(f"阶段 0 配置检查 · ❌ {message} · 耗时 {elapsed(started):.2f} 秒")
        exit_code = 2
        status, status_text = "configuration-error", "配置错误"
    else:
        log(f"阶段 0 配置检查 · ✅ 已读取账号配置 · 耗时 {elapsed(started):.2f} 秒")
        for number, cookie in accounts:
            state, account_code = run_account(number, cookie, dry_run)
            totals[state] += 1
            exit_code = max(exit_code, account_code)
        if exit_code:
            if totals["failed"] < len(accounts):
                status, status_text = "partial-failure", "部分账号失败"
            else:
                status, status_text = "failure", "全部账号失败"
        elif dry_run:
            status, status_text = "dry-run", "预演通过"
        else:
            status, status_text = "success", "打卡已核验"

    failed = len(accounts) if bad_flag else totals["failed"]
    succeeded = totals["success"] + totals["alreadyComplete"] + totals["skipped"]
    body = f"{status_text}。账号总数 {len(accounts)}，成功 {succeeded}，失败 {failed}。"
    if dry_run and totals["skipped"]:
        body += f"离线预演通过 {totals['skipped']} 个账号，打卡动作已跳过。"
    log("阶段 5 Qinglong 通知 · 开始")
    notify_start = time.monotonic()
    notice, notice_text = notify_summary(body, dry_run)
    notice_icon = {"dispatched": "✅", "preview": "⏭️", "disabled": "⏭️"}.get(notice, "⚠️")
    log(f"阶段 5 Qinglong 通知 · {notice_icon} {notice_text} · 耗时 {elapsed(notify_start):.2f} 秒")
    finished_at = datetime.now().astimezone()
    duration = round(elapsed(started), 2)
    log("----------------------------------------")
    log(f"任务统计 · {body}")
    log(f"子任务统计 · 总数 {sum(totals.values())} · 成功 {totals['success']} · 已完成 {totals['alreadyComplete']}"
        f" · 跳过 {totals['skipped']} · 失败 {totals['failed']}")
    log(f"完成时间 {finished_at:%Y-%m-%d %H:%M:%S %z} · 总耗时 {duration:.2f} 秒 · 通知 {notice_text}")
    log(f"{'❌' if exit_code else '✅'} 最终状态 {status_text} · 退出码 {exit_code}")
    summary = {
        "task": NAME, "mode": mode, "status": status, "exitCode": exit_code,
        "accounts": {"total": len(accounts), "success": succeeded, "failed": failed},
        "tasks": {"total": sum(totals.values()), **totals},
        "startedAt": started_at.isoformat(timespec="seconds"),
        "finishedAt": finished_at.isoformat(timespec="seconds"),
        "durationSeconds": duration, "notification": notice,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(notification_worker() if sys.argv[1:] == ["--qinglong-notify"] else main())
