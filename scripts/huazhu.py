#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: 华住会签到
# cron: 5 9 * * *
# Copyright (C) 2026  Dimlitter
# Licensed under the GNU General Public License v3.0 (see LICENSE).
# 基于 Dimlitter/huazhu-auto-checkin 的 checkin.py（GPL-3.0）独立维护。
# qinglong-notification-tasks: 每日签到, 签到状态查询
"""
在华住会 App 或网页登录后，从发往 appgw.huazhu.com 的请求中复制 Cookie
里的 userToken 值，填入 HZ_TOKEN，每个非空行一个账号。请勿分享该值。
设置 HZ_DRY_RUN=1 可在断网环境校验配置。默认由青龙在本地时间 09:05 调度。
"""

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

import asyncio
import builtins
import fnmatch
import http.client
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from http.cookiejar import CookieJar
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from typing import NamedTuple

TASK_NAME = "华住会签到"
TASKS = ("每日签到", "签到状态查询")
API_BASE = "https://appgw.huazhu.com"
SIGN_IN_PATH = "/game/sign_in"
SIGN_HEADER_PATH = "/game/sign_header"
MAX_RESPONSE_BYTES = 256 * 1024
RETRY_HTTP_CODES = {500, 502, 503, 504}
TRUE_VALUES = {"1", "true", "yes", "on"}
STATES = {
    "success": "✅ 成功",
    "already_complete": "☑️ 已完成",
    "skipped": "⏭️ 跳过",
    "failed": "❌ 失败",
}
FINAL_STATUS = {
    "success": "成功",
    "dry-run": "断网预演",
    "partial-failure": "部分失败",
    "failure": "失败",
    "configuration-error": "配置错误",
}
NOTIFICATION_STATUS = {
    "disabled": "已关闭",
    "dry-run": "断网预演",
    "sent": "已调用",
    "unavailable": "不可用",
    "failed": "发送失败",
}
TOKEN_FORMAT = re.compile(r"[\x21-\x3a\x3c-\x7e]{8,}")
PHONE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d[- ]?\d{4}[- ]?\d{4}(?!\d)")
SENSITIVE_LABEL = re.compile(
    r"(?:cookie|token|authorization|session(?:[_ -]?id)?|signature|device[_ -]?id|手机号|设备标识)\s*[:=：]"
    r"|\bbearer\s+\S+",
    re.IGNORECASE,
)
SESSION_WARNING = re.compile(
    r"验证码|安全验证|验证后|验证失败|访问频繁|风控|频率限制|限流|登录过期|未登录|captcha|challenge|rate limit",
    re.IGNORECASE,
)


class TaskError(Exception):
    """可以显示给用户的固定错误信息。"""


class ServiceStop(TaskError):
    """需要终止当前账号的后续请求。"""


class Outcome(NamedTuple):
    state: str
    detail: str
    identity: str = ""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def parse_int_env(name, default, minimum, maximum):
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        value = minimum - 1
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须是 {minimum} 到 {maximum} 的整数")
    return value


def load_accounts():
    lines = (line.strip(" \t\r") for line in os.getenv("HZ_TOKEN", "").split("\n"))
    return list(dict.fromkeys(line for line in lines if line))


def require_normal_session(code, info=""):
    if str(code) in {"401", "403"}:
        raise ServiceStop("登录失效或访问受限，请在华住会确认后更新 HZ_TOKEN")
    if str(code) == "429":
        raise ServiceStop("服务限流，已停止当前账号")
    if str(code) == "9000" or SESSION_WARNING.search(info):
        raise ServiceStop("服务要求验证或暂缓访问，请在华住会确认")


def refreshed_token(response, sign_request, current):
    cookies = CookieJar()
    status_request = urllib.request.Request(API_BASE + SIGN_HEADER_PATH)
    try:
        cookies.extract_cookies(response, sign_request)
        cookies.add_cookie_header(status_request)
        cookie = SimpleCookie(status_request.get_header("Cookie", "")).get("userToken")
    except (CookieError, ValueError, OverflowError):
        return None
    if cookie and cookie.value != current and TOKEN_FORMAT.fullmatch(cookie.value):
        return cookie.value
    return None


def http_get_json(path, token, timeout, retries, retry_delay, *, stage):
    request = urllib.request.Request(
        API_BASE + path,
        method="GET",
        headers={
            "Cookie": "userToken=" + token,
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Version/4.0 Chrome/114 Mobile Safari/537.36"
            ),
            "Referer": "https://cdn.huazhu.com/hzapp-signinfe/",
            "Origin": "https://cdn.huazhu.com",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    opener = urllib.request.build_opener(NoRedirect())
    for attempt in range(retries + 1):
        started = time.monotonic()
        try:
            with opener.open(request, timeout=timeout) as response:
                require_normal_session(response.status)
                if not 200 <= response.status < 300:
                    raise TaskError(f"接口返回 HTTP {response.status}")
                body = response.read(MAX_RESPONSE_BYTES + 1)
                fresh = None
                if path.startswith(SIGN_IN_PATH + "?"):
                    fresh = refreshed_token(response, request, token)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            require_normal_session(code)
            if 300 <= code < 400:
                raise ServiceStop("接口要求跳转，请在华住会检查登录") from None
            if code not in RETRY_HTTP_CODES:
                raise TaskError(f"接口返回 HTTP {code}") from None
            error = f"接口返回 HTTP {code}"
        except TimeoutError:
            error = "网络请求超时"
        except (OSError, http.client.HTTPException):
            error = "网络请求失败"
        else:
            return decode_payload(body), fresh

        if attempt == retries:
            raise TaskError(error)
        wait = retry_delay * (attempt + 1)
        log(f"⚠️ {stage} {error}，耗时 {time.monotonic() - started:.2f} 秒，"
            f"{wait} 秒后重试（{attempt + 1}/{retries}）")
        time.sleep(wait)


def decode_payload(body):
    if len(body) > MAX_RESPONSE_BYTES:
        raise TaskError("接口响应超过安全上限")
    if body.lstrip().startswith(b"<"):
        raise ServiceStop("接口返回网页，请在华住会检查登录及验证状态")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise TaskError("接口未返回有效 JSON") from None
    if not isinstance(payload, dict):
        raise TaskError("接口 JSON 顶层结构无效")
    content = payload.get("content")
    if isinstance(content, dict) and content.get("riskResult"):
        raise ServiceStop("服务要求验证，已停止当前账号")
    info = payload.get("message") or payload.get("msg")
    require_normal_session(payload.get("code"), info if isinstance(info, str) else "")
    return payload


def classify_sign(payload):
    code = str(payload.get("code"))
    if code == "200":
        return Outcome("success", "签到成功")
    if code == "5004":
        return Outcome("already_complete", "今日已签到")
    detail = f"（业务码 {code}）" if re.fullmatch(r"[0-9]{1,6}", code) else ""
    raise TaskError(f"签到业务未成功{detail}，请确认账号状态或更新 HZ_TOKEN")


def safe_result(value, secrets):
    if type(value) not in (str, int, float):
        return ""
    text = str(value)
    if not text.strip() or re.search(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]", text):
        return ""
    if any(secret in text for secret in secrets) or PHONE.search(text) or SENSITIVE_LABEL.search(text):
        return ""
    return text


def extract_public_identity(payload, secrets):
    content = payload.get("content")
    for obj in (content, payload):
        if not isinstance(obj, dict):
            continue
        for key in (
            "nickName", "nickname", "userName", "username", "displayName", "memberName",
            "name", "uid", "userId", "memberId",
        ):
            identity = safe_result(obj.get(key), secrets)
            if identity:
                return identity
    return ""


def format_header_summary(payload, secrets):
    code = payload.get("code")
    if code is not None and str(code) not in {"0", "200"}:
        raise TaskError("签到状态查询业务未成功")
    content = payload.get("content")
    if not isinstance(content, dict):
        raise TaskError("签到状态响应缺少内容")
    parts = []
    for field, label in (("memberPoint", "积分{}"), ("yearSignInCount", "今年累计签到{}天")):
        value = safe_result(content.get(field), secrets)
        if re.fullmatch(r"[0-9]{1,24}(?:\.[0-9]{1,8})?", value):
            parts.append(label.format(value))
    if not parts:
        raise TaskError("签到状态响应缺少有效的积分或累计签到天数")
    return "，".join(parts)


def run_account(index, total, token, secrets, dry_run, timeout, retries, retry_delay):
    started = time.monotonic()
    print(f"==== 账号 {index}/{total} 开始 ====", flush=True)
    valid = TOKEN_FORMAT.fullmatch(token) is not None
    results = []
    stopped = False
    for number, task in enumerate(TASKS, 1):
        stage = f"阶段 {number}/{len(TASKS)} {task}"
        stage_started = time.monotonic()
        try:
            if stopped:
                result = Outcome("skipped", "当前账号已停止请求")
            elif not valid:
                raise ServiceStop("HZ_TOKEN 格式无效，请复制完整的 userToken 值")
            elif dry_run:
                result = Outcome("skipped", "凭据格式已校验，未发起请求")
            elif number == 1:
                path = f"{SIGN_IN_PATH}?date={int(time.time())}"
                payload, fresh = http_get_json(path, token, timeout, 0, retry_delay, stage=stage)
                if fresh:
                    secrets.add(fresh)
                result = classify_sign(payload)
                if fresh:
                    # 续发凭据仅用于本次账号的状态查询，无持久化。
                    token = fresh
                result = result._replace(identity=extract_public_identity(payload, secrets))
            else:
                payload, _ = http_get_json(
                    SIGN_HEADER_PATH, token, timeout, retries, retry_delay, stage=stage
                )
                result = Outcome(
                    "success", format_header_summary(payload, secrets),
                    extract_public_identity(payload, secrets),
                )
        except TaskError as exc:
            stopped = isinstance(exc, ServiceStop)
            result = Outcome("failed", str(exc))
        results.append(result)
        identity = f" · 公开身份：{result.identity}" if result.identity else ""
        log(f"{STATES[result.state]} · {stage} · {result.detail}{identity}"
            f"（{time.monotonic() - stage_started:.2f} 秒）")

    counts = count_states(result.state for result in results)
    log(f"本账号任务总数：{len(results)} · {format_counts(counts)}"
        f" · 耗时：{time.monotonic() - started:.2f} 秒")
    print(f"==== 账号 {index}/{total} 完成 ====", flush=True)
    return results


def count_states(states):
    counts = dict.fromkeys(STATES, 0)
    for state in states:
        counts[state] += 1
    return counts


def account_state(results):
    if any(result.state == "failed" for result in results):
        return "failed"
    return results[0].state


def format_counts(counts):
    return " · ".join(f"{label}：{counts[state]}" for state, label in STATES.items())


def notification_enabled():
    gate = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if gate in {"0", "false", "no", "off"}:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        # 发布包把已上架脚本的通知授权写入全局开关。
        return gate in TRUE_VALUES
    names = (
        "e2926d00ddd5ce46", "scripts/huazhu.py", "huazhu.py", "huazhu",
        "scripts/huazhu_checkin.py", "huazhu_checkin.py", "checkin.py", "candidate.py",
        Path(__file__).name.lower(), Path(__file__).as_posix().lower(),
    )
    selectors = re.split(r"[,;\s]+", selection.strip().lower())
    return any(fnmatch.fnmatchcase(name, selector) for selector in selectors for name in names)


PYTHON_NOTIFY = """
import asyncio
import importlib
import importlib.util
import inspect
import json
import sys

sys.path.insert(0, sys.argv[1])
data = json.load(sys.stdin)
options = [("QLAPI", "systemNotify", None), ("notify", "send", None)]
options.extend(("qinglong_notify", "send", path) for path in data["paths"])
for module_name, method, path in options:
    try:
        if path:
            spec = importlib.util.spec_from_file_location(module_name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        else:
            module = importlib.import_module(module_name)
        sender = getattr(module, method, None)
    except Exception:
        continue
    if not callable(sender):
        continue
    try:
        result = sender(data["title"], data["body"])
        if inspect.isawaitable(result):
            async def settle():
                return await result
            result = asyncio.run(settle())
    except Exception:
        sys.exit(1)
    sys.exit(1 if result is False else 0)
sys.exit(3)
"""

JS_NOTIFY = """
const fs = require('fs');
const data = JSON.parse(fs.readFileSync(0, 'utf8'));
(async () => {
  for (const path of data.paths) {
    let notifier;
    try { notifier = require(path); } catch { continue; }
    if (typeof notifier.sendNotify !== 'function') continue;
    try {
      const result = await notifier.sendNotify(data.title, data.body);
      process.exit(result === false ? 1 : 0);
    } catch { process.exit(1); }
  }
  process.exit(3);
})();
"""


def run_notifier(command, body, paths):
    env = os.environ.copy()
    env.pop("HZ_TOKEN", None)
    try:
        result = subprocess.run(
            command,
            input=json.dumps({"title": TASK_NAME, "body": body, "paths": paths}),
            text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=30, env=env, check=False,
        )
    except OSError:
        return "unavailable"
    except subprocess.TimeoutExpired:
        return "failed"
    return {0: "sent", 3: "unavailable"}.get(result.returncode, "failed")


async def settle_notification(result):
    return await asyncio.wait_for(result, timeout=30)


def send_notification(body, dry_run):
    if not notification_enabled():
        return "disabled"
    if dry_run:
        return "dry-run"
    try:
        api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
        sender = getattr(api, "systemNotify", None)
        if callable(sender):
            with open(os.devnull, "w") as quiet, redirect_stdout(quiet), redirect_stderr(quiet):
                result = sender(TASK_NAME, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(settle_notification(result))
            return "failed" if result is False else "sent"

        folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
        override = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
        if override:
            folders.insert(0, Path(override).absolute())
        py_paths = [str(folder / "notify.py") for folder in folders if (folder / "notify.py").is_file()]
        python_command = [sys.executable, "-c", PYTHON_NOTIFY, str(Path(__file__).resolve().parent)]
        result = run_notifier(python_command, body, py_paths)
        if result == "unavailable":
            node = shutil.which("node")
            js_paths = [str(folder / "sendNotify.js") for folder in folders if (folder / "sendNotify.js").is_file()]
            if node and js_paths:
                return run_notifier([node, "-e", JS_NOTIFY], body, js_paths)
        return result
    except Exception:
        return "failed"


def finish(started, started_at, dry_run, results, secrets, config_error=""):
    account_counts = count_states(account_state(outcomes) for outcomes in results)
    details = {
        task: count_states(outcomes[index].state for outcomes in results)
        for index, task in enumerate(TASKS)
    }
    task_counts = {state: sum(counts[state] for counts in details.values()) for state in STATES}
    if config_error:
        status, exit_code = "configuration-error", 2
    elif account_counts["failed"]:
        status = "partial-failure" if account_counts["failed"] < len(results) else "failure"
        exit_code = 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0

    body = [f"账号统计 · 总数：{len(results)} · {format_counts(account_counts)}",
            f"最终状态：{FINAL_STATUS[status]}"]
    if config_error:
        body.append(config_error)
    for index, (task, counts) in enumerate(details.items()):
        body.append(f"{task} · {format_counts(counts)}")
        body.extend(f"账号 {number}：{outcomes[index].detail}" for number, outcomes in enumerate(results, 1))

    try:
        footer, _ = random_text(dry_run=dry_run)
    except http.client.HTTPException:
        footer = ""
    if not safe_result(footer, secrets):
        local = [line for line in _QL_RANDOM_TEXT_FALLBACKS if safe_result(line, secrets)]
        footer = _ql_text_random.choice(local) if local else "本轮执行结束。"
    notification = send_notification("\n".join([*body, footer]), dry_run)
    finished_at = datetime.now().astimezone()
    elapsed = time.monotonic() - started
    print("📊 === 汇总统计 ===")
    for title, total, counts in (
        ("任务统计", len(results) * len(TASKS), task_counts),
        ("账号统计", len(results), account_counts),
    ):
        print(f"{title} · 总数：{total}")
        for state, label in STATES.items():
            print(f"{label}：{counts[state]}")
    print(f"总耗时：{elapsed:.2f} 秒")
    print(f"完成时间：{finished_at:%Y-%m-%d %H:%M:%S}")
    print(f"最终状态：{FINAL_STATUS[status]}")
    print(f"通知状态：{NOTIFICATION_STATUS[notification]}")

    def legacy_counts(counts, total):
        return {
            "total": total, "success": counts["success"], "failed": counts["failed"],
            "alreadyComplete": counts["already_complete"], "skipped": counts["skipped"],
        }

    summary = {
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": legacy_counts(account_counts, len(results)),
        "tasks": legacy_counts(task_counts, len(results) * len(TASKS)),
        "task_details": details,
        "notification": notification,
        "elapsedSeconds": round(elapsed, 3),
        "startedAt": started_at.strftime("%Y-%m-%d %H:%M:%S%z"),
        "finishedAt": finished_at.strftime("%Y-%m-%d %H:%M:%S%z"),
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


def main():
    started = time.monotonic()
    started_at = datetime.now().astimezone()
    dry_run = os.getenv("HZ_DRY_RUN", "").strip().lower() in TRUE_VALUES
    accounts = load_accounts()
    secrets = {token for token in accounts if len(token) >= 8}
    print(f"==== {TASK_NAME} 开始 ====")
    print(f"开始时间：{started_at:%Y-%m-%d %H:%M:%S}")
    print(f"运行模式：{'断网预演' if dry_run else '正式执行'}")
    print(f"账号数量：{len(accounts)}", flush=True)

    try:
        if not accounts:
            raise ValueError("未配置 HZ_TOKEN，请按每行一个 userToken 填写")
        timeout = parse_int_env("HZ_TIMEOUT", 25, 1, 60)
        retries = parse_int_env("HZ_RETRY_TIMES", 3, 0, 5)
        retry_delay = parse_int_env("HZ_RETRY_DELAY", 5, 0, 120)
        account_gap = parse_int_env("HZ_ACCOUNT_GAP", 2, 0, 30)
    except ValueError as exc:
        message = str(exc)
        log(f"❌ 配置错误：{message}")
        return finish(started, started_at, dry_run, [], secrets, message)

    results = []
    for index, token in enumerate(accounts, 1):
        results.append(run_account(
            index, len(accounts), token, secrets, dry_run, timeout, retries, retry_delay,
        ))
        if index % 10 == 0 or index == len(accounts):
            log(f"📊 账号进度：{index}/{len(accounts)}（{index * 100 / len(accounts):.1f}%）")
        if index < len(accounts) and not dry_run and account_gap:
            time.sleep(account_gap)
    return finish(started, started_at, dry_run, results, secrets)


if __name__ == "__main__":
    sys.exit(main())
