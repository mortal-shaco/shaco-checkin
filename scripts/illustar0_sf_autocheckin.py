#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: SF轻小说签到
# cron: 16 9 * * *
# publish-path: scripts/illustar0_sf_autocheckin.py
"""SF轻小说（SFACG / 菠萝包）每日签到（独立维护版）。

发布路径：
  scripts/illustar0_sf_autocheckin.py

功能：
  - 校验登录会话并展示脱敏身份、火券余额、VIP 等级
  - 调用 newSignInfo 完成每日签到（已签视为成功）
  - 阅读及听书任务请在菠萝包 App 内使用并领取
  - 支持多账号、完全断网预演、时间轴日志与青龙通知

环境变量：
  SFACG_COOKIE         必填。每个非空行一个账号 Cookie。
                       登录 SF轻小说 App 后抓包 api.sfacg.com 请求，复制 Cookie
                       （至少含 session_APP 与 .SFCommunity）。
                       同一账号若需单独 sfsecurity，可写成：
                       Cookie值|sfsecurity完整值
                       （仅按第一个 | 分割，Cookie 内的 ; = 不用于分账号）。
  SFACG_AUTHORIZATION  可选。本人正常 App 会话中的 Authorization 头。
  SFACG_SFSECURITY     可选。本人同一会话的 sfsecurity 原值；账号行可覆盖。
  SFACG_DRY_RUN        1/true/yes/on 开启完全断网预演。
  SFACG_TIMEOUT        单次请求超时秒数，默认 20，范围 5~60。
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS / QINGLONG_NOTIFY_DIR 见通知策略

来源与许可：
  Illustar0/SF_AutoCheckIn CheckIn.py
  @ 0a4af5015e664060003f7ce6f332c884221b9e14
  Copyright (c) 2021 XCwosjw
  SPDX-License-Identifier: MIT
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

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CATALOG_ID = "11d080ed77bec3d2"
TASK_NAME = "SF轻小说签到"
PUBLISH_PATH = "scripts/illustar0_sf_autocheckin.py"
PUBLISH_FILENAME = "illustar0_sf_autocheckin.py"
API_BASE = "https://api.sfacg.com"
USER_AGENT = "qinglong-sfacg-checkin/1.0"
ACCEPT = "application/vnd.sfacg.api+json;version=1"
MAX_RESPONSE_BYTES = 256 * 1024
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {
    "success": "✅",
    "alreadyComplete": "☑️",
    "skipped": "⏭️",
    "warning": "⚠️",
    "failure": "❌",
}
MSG_NEED_LOGIN = "需要登录才能访问该资源"
MSG_MAINTENANCE = "签到系统在每日凌晨0~1点之间进行维护,请您选在其他时间签到哦"
MSG_ALREADY = "您今天已经签过到了,请明天再来"
SECRETS: List[str] = []


def now_text() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


def clock() -> str:
    return datetime.now().astimezone().strftime("%H:%M:%S")


def log(message: str) -> None:
    print("[{}] {}".format(clock(), message), flush=True)


def truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def beijing_date() -> str:
    utc_now = datetime.now(timezone.utc)
    bj = utc_now.astimezone(timezone(timedelta(hours=8)))
    return bj.strftime("%Y-%m-%d")


def parse_timeout() -> float:
    raw = os.getenv("SFACG_TIMEOUT", "20").strip() or "20"
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("SFACG_TIMEOUT 必须是 5 到 60 的整数") from exc
    if value < 5 or value > 60:
        raise ValueError("SFACG_TIMEOUT 必须是 5 到 60 的整数")
    return float(value)


def redact(text: Any, limit: int = 200) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    for secret in sorted({item for item in SECRETS if item}, key=len, reverse=True):
        if secret and secret in value:
            value = value.replace(secret, "[已隐藏]")
    value = re.sub(
        r"(?i)(cookie|token|authorization|session_APP|\.SFCommunity|sfsecurity|sign|devicetoken|nonce)\s*[:=]\s*[^\s,;|&]+",
        "[敏感字段已隐藏]",
        value,
    )
    value = re.sub(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", value)
    return value[:limit] if value else "未提供业务消息"


def remember_secret(value: str) -> None:
    value = (value or "").strip()
    if not value:
        return
    SECRETS.append(value)
    for part in re.split(r"[;&|]", value):
        part = part.strip()
        if "=" in part:
            _, rhs = part.split("=", 1)
            rhs = rhs.strip()
            if len(rhs) >= 4:
                SECRETS.append(rhs)
        elif len(part) >= 8:
            SECRETS.append(part)


class ServiceStop(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ServiceStop("接口要求跳转，请在菠萝包 App 检查登录")


def require_normal_session(code: Any, message: str = "") -> None:
    if str(code) in {"401", "403", "429"} or MSG_NEED_LOGIN in message or re.search(
        r"验证码|安全验证|验证后|验证失败|频率限制|访问频繁|风控|限流|登录过期|captcha|challenge|rate limit",
        message,
        re.IGNORECASE,
    ):
        raise ServiceStop("服务要求重新登录、验证或暂缓访问，请在菠萝包 App 确认")


def load_accounts() -> List[Dict[str, str]]:
    raw = os.getenv("SFACG_COOKIE", "").replace("\r\n", "\n")
    lines = [line.strip() for line in raw.split("\n") if line.strip()]
    if not lines:
        raise ValueError(
            "未配置 SFACG_COOKIE；请按每行一个账号填写 Cookie（含 session_APP 与 .SFCommunity）"
        )
    global_security = os.getenv("SFACG_SFSECURITY", "").strip()
    accounts: List[Dict[str, str]] = []
    seen = set()
    for line in lines:
        if "|" in line:
            cookie, security = line.split("|", 1)
            cookie = cookie.strip()
            security = security.strip()
        else:
            cookie = line
            security = global_security
        cookies = dict(item.strip().split("=", 1) for item in cookie.split(";") if "=" in item)
        if not any(cookies.get(name) for name in ("session_APP", ".SFCommunity", "SFCommunity")):
            raise ValueError("SFACG_COOKIE 缺少已登录会话字段，请从菠萝包 App 检查")
        if len(cookie) < 12 or any(ord(char) < 32 or ord(char) == 127 for char in cookie + security):
            raise ValueError("SFACG_COOKIE 或 sfsecurity 格式无效，请提供本人会话原值")
        session = next(cookies[key] for key in ("session_APP", ".SFCommunity", "SFCommunity") if cookies.get(key))
        if session in seen:
            continue
        seen.add(session)
        remember_secret(cookie)
        if security:
            remember_secret(security)
        accounts.append({"cookie": cookie, "sfsecurity": security})
    return accounts


def build_headers(cookie: str, sfsecurity: Optional[str], *, json_body: bool = False) -> Dict[str, str]:
    headers = {"Accept": ACCEPT, "User-Agent": USER_AGENT, "Cookie": cookie}
    authorization = os.getenv("SFACG_AUTHORIZATION", "").strip()
    if authorization:
        if any(ord(char) < 32 or ord(char) == 127 for char in authorization):
            raise ValueError("SFACG_AUTHORIZATION 含控制字符")
        remember_secret(authorization)
        headers["Authorization"] = (
            authorization if " " in authorization else "Basic " + authorization
        )
    if sfsecurity:
        headers["sfsecurity"] = sfsecurity
    if json_body:
        headers["Content-Type"] = "application/json; charset=UTF-8"
    return headers


def request_json(
    method: str,
    path: str,
    cookie: str,
    sfsecurity: Optional[str],
    timeout: float,
    data: Optional[bytes] = None,
) -> Dict[str, Any]:
    url = API_BASE + path
    headers = build_headers(cookie, sfsecurity, json_body=data is not None)
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        require_normal_session(exc.code)
        if exc.code == 400:
            try:
                failure = json.loads(exc.read(MAX_RESPONSE_BYTES + 1))
            except (UnicodeDecodeError, ValueError):
                failure = {}
            if isinstance(failure, dict):
                message = status_msg(failure)
                require_normal_session(status_http(failure), message)
                if path == "/user/newSignInfo" and (MSG_ALREADY in message or "已经签过" in message):
                    return failure
        raise RuntimeError("接口返回 HTTP {}".format(exc.code)) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", None)
        reason_name = type(reason).__name__ if reason is not None else "网络错误"
        raise RuntimeError("网络请求失败（{}）".format(reason_name)) from exc
    except TimeoutError as exc:
        raise RuntimeError("网络请求超时") from exc
    require_normal_session(status)
    if status < 200 or status >= 300:
        raise RuntimeError("接口返回 HTTP {}".format(status))
    if len(body) > MAX_RESPONSE_BYTES:
        raise RuntimeError("接口响应超过安全上限")
    if body.lstrip().startswith(b"<"):
        raise ServiceStop("接口返回网页，请在菠萝包 App 确认登录及验证状态")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("接口未返回有效 JSON") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("接口 JSON 顶层结构无效")
    require_normal_session(status_http(payload), status_msg(payload))
    return payload


def status_msg(payload: Dict[str, Any]) -> str:
    status = payload.get("status")
    if isinstance(status, dict):
        return str(status.get("msg") or "").strip()
    return str(payload.get("msg") or payload.get("message") or "").strip()


def status_http(payload: Dict[str, Any]) -> Optional[int]:
    status = payload.get("status")
    if isinstance(status, dict) and status.get("httpCode") is not None:
        try:
            return int(status.get("httpCode"))
        except (TypeError, ValueError):
            return None
    return None


def extract_identity(user_payload: Dict[str, Any]) -> Optional[str]:
    data = user_payload.get("data")
    if not isinstance(data, dict):
        data = user_payload
    for key in ("nickName", "nickname", "userName", "username", "displayName", "name"):
        value = data.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text and redact(text, len(text)) == text:
            return text[:1] + "***"
    return None


def money_summary(money_payload: Dict[str, Any]) -> str:
    data = money_payload.get("data")
    if not isinstance(data, dict):
        return ""
    parts = []
    if data.get("fireMoneyRemain") is not None:
        parts.append("火券{}".format(data.get("fireMoneyRemain")))
    if data.get("vipLevel") is not None:
        parts.append("VIP{}".format(data.get("vipLevel")))
    return " ".join(parts)


def classify_sign(payload: Dict[str, Any]) -> Tuple[str, str]:
    msg = status_msg(payload)
    if MSG_NEED_LOGIN in msg:
        raise RuntimeError("鉴权失败：Cookie 无效或已过期，请更新 SFACG_COOKIE")
    if MSG_MAINTENANCE in msg:
        raise RuntimeError("签到系统维护中（每日 0~1 点），请稍后再试")
    if MSG_ALREADY in msg or "已经签过" in msg:
        return "already", msg or "今日已签到"
    http_code = status_http(payload)
    if http_code is not None and http_code >= 400:
        raise RuntimeError("签到业务失败：{}".format(redact(msg or ("HTTP " + str(http_code)))))
    if http_code == 200 or payload.get("success") is True:
        return "success", msg or "签到成功"
    raise RuntimeError("未收到明确签到结果，请在菠萝包 App 查询")


def sign_payload() -> bytes:
    body = {
        "seconds": 0,
        "readingDate": beijing_date(),
        "entityType": 2,
    }
    return json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def verify_login(
    cookie: str, sfsecurity: Optional[str], timeout: float
) -> Tuple[str, str]:
    user = request_json("GET", "/user?", cookie, sfsecurity, timeout)
    msg = status_msg(user)
    if MSG_NEED_LOGIN in msg:
        raise RuntimeError("鉴权失败：Cookie 无效或已过期，请更新 SFACG_COOKIE")
    identity = extract_identity(user)
    if not identity:
        http_code = status_http(user)
        raise RuntimeError(
            "无法读取账号昵称（httpCode={}）：{}".format(
                http_code if http_code is not None else "未知",
                redact(msg),
            )
        )
    summary = ""
    try:
        money = request_json("GET", "/user/money", cookie, sfsecurity, timeout)
        summary = money_summary(money)
    except ServiceStop:
        raise
    except Exception as exc:
        log(
            "{} 火券信息查询跳过：{}".format(
                ICONS["warning"],
                redact(exc) if isinstance(exc, RuntimeError) else type(exc).__name__,
            )
        )
    return identity, summary


def run_account(index: int, account: Dict[str, str], dry_run: bool, timeout: float) -> Dict[str, Any]:
    started = time.monotonic()
    stages = ("登录及余额", "每日签到", "阅读和听书任务")
    stats = {"total": len(stages), "success": 0, "already": 0, "skipped": 0, "failed": 0}
    identity = "账号{}".format(index)
    errors: List[str] = []
    cookie, sfsecurity = account["cookie"], account.get("sfsecurity") or None
    stopped = False
    log("👤 账号{} 开始".format(index))
    for step, stage in enumerate(stages, 1):
        stage_started = time.monotonic()
        prefix = "[账号{}][{}/{}] {}".format(index, step, len(stages), stage)
        log("🔹 {} 开始".format(prefix))
        try:
            if dry_run or stopped or step == 3:
                outcome = "skipped"
                if dry_run:
                    message = "断网预演"
                elif stopped:
                    message = "当前账号已停止"
                else:
                    message = "请在菠萝包 App 内完成真实阅读或听书并领取"
            elif step == 1:
                identity, balance = verify_login(cookie, sfsecurity, timeout)
                outcome, message = "success", "身份={} {}".format(identity, balance)
            else:
                payload = request_json("PUT", "/user/newSignInfo", cookie, sfsecurity, timeout, data=sign_payload())
                outcome, message = classify_sign(payload)
        except (RuntimeError, ValueError) as exc:
            stopped = step == 1 or isinstance(exc, ServiceStop)
            outcome, message = "failed", redact(exc)
            errors.append(message)
        stats[outcome] += 1
        icon = ICONS[{"already": "alreadyComplete", "failed": "failure"}.get(outcome, outcome)]
        log("{} {} {}（{:.2f}秒）".format(prefix, icon, redact(message), time.monotonic() - stage_started))
    elapsed = time.monotonic() - started
    log("[账号{}] 身份={}；任务总数={}，成功={}，已完成={}，跳过={}，失败={}，耗时={:.2f}秒".format(
        index, identity, stats["total"], stats["success"], stats["already"], stats["skipped"], stats["failed"], elapsed
    ))
    return {"index": index, "identity": identity, "ok": stats["failed"] == 0,
            "stats": stats, "elapsed": elapsed, "errors": errors}


def notification_selected() -> bool:
    if "QINGLONG_NOTIFY_SCRIPTS" not in os.environ:
        return True
    raw = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    if not raw.strip():
        return False
    selectors = [part for part in re.split(r"[,;\s]+", raw.strip()) if part]
    script_path = str(Path(__file__).as_posix())
    names = {
        CATALOG_ID,
        Path(__file__).name,
        "candidate.py",
        "CheckIn.py",
        PUBLISH_FILENAME,
        PUBLISH_PATH,
        "scripts/sfacg_checkin.py",
        "sfacg_checkin.py",
        script_path,
    }
    for selector in selectors:
        if selector == "*":
            return True
        if any(fnmatch.fnmatch(name, selector) for name in names):
            return True
    return False


def notification_enabled() -> bool:
    value = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return notification_selected()
    if value not in {"", "auto"}:
        log("{} QINGLONG_NOTIFY 值无效，按 auto 处理".format(ICONS["warning"]))
    return notification_selected()


def python_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    return paths


def js_notifier_paths() -> List[Path]:
    paths: List[Path] = []
    notify_dir = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if notify_dir:
        paths.append(Path(notify_dir) / "sendNotify.js")
    paths.extend(
        [Path("/ql/data/scripts/sendNotify.js"), Path("/ql/scripts/sendNotify.js")]
    )
    return paths


def send_notification(title: str, body: str, dry_run: bool) -> str:
    if not notification_enabled():
        log("通知状态：已按 QINGLONG_NOTIFY 或脚本选择规则关闭")
        return "disabled"
    if dry_run:
        log("通知状态：断网预演中仅生成脱敏通知摘要，不调用通知网络")
        return "dry-run"

    python_runner = (
        "import importlib,importlib.util,json,sys;"
        "sys.path.insert(0,sys.argv[2]);"
        "p=sys.argv[1];"
        "s=importlib.util.spec_from_file_location('qinglong_notify',p) if p else None;"
        "m=importlib.util.module_from_spec(s) if s else importlib.import_module('notify');"
        "s.loader.exec_module(m) if s else None;"
        "a=json.load(sys.stdin);m.send(a['title'],a['body'])"
    )
    paths: List[Optional[Path]] = [None] + [
        path for path in python_notifier_paths() if path.is_file()
    ]
    for path in paths:
        try:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    python_runner,
                    str(path) if path else "",
                    str(Path(__file__).resolve().parent),
                ],
                input=json.dumps({"title": title, "body": body}, ensure_ascii=False),
                text=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if completed.returncode == 0:
                log("通知状态：{} 已调用".format("notify.py" if path else "notify.send"))
                return "sent"
        except Exception:
            continue

    node = shutil.which("node")
    if node:
        js_runner = (
            "const n=require(process.argv[1]);"
            "Promise.resolve(n.sendNotify(process.argv[2],process.argv[3]))"
            ".then(()=>process.exit(0)).catch(()=>process.exit(1));"
        )
        for path in js_notifier_paths():
            if not path.is_file():
                continue
            try:
                result = subprocess.run(
                    [node, "-e", js_runner, str(path), title, body],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0:
                    log("通知状态：sendNotify.js 已调用")
                    return "sent"
            except Exception:
                continue

    log(
        "{} 通知状态：未找到可用通知器或通知发送失败，不改变业务退出码".format(
            ICONS["warning"]
        )
    )
    return "unavailable"


def print_summary(summary: Dict[str, Any]) -> None:
    print(
        "TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
        flush=True,
    )


def finish_config_error(
    started_at: str, overall_started: float, dry_run: bool, message: str
) -> int:
    log("账号数量：0")
    log("[0/0] {} 配置错误：{}".format(ICONS["failure"], message))
    account_line = "账号统计：总数 0，成功 0，失败 0，配置错误 1"
    task_line = "子任务统计：总数 0，成功 0，已完成 0，跳过 0，失败 0"
    body = f"{account_line}\n{task_line}\n状态：配置错误"
    footer, _ = random_text(dry_run=dry_run)
    notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
    finished_at = now_text()
    print("-" * 56, flush=True)
    print(account_line, flush=True)
    print(task_line, flush=True)
    print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started), flush=True)
    print("完成时间：{}".format(finished_at), flush=True)
    print("通知状态：{}".format(notify_state), flush=True)
    print("最终状态：CONFIG_ERROR", flush=True)
    print_summary(
        {
            "status": "configuration-error",
            "mode": "dry-run" if dry_run else "live",
            "accounts": {"total": 0, "success": 0, "failed": 1},
            "tasks": {
                "total": 0,
                "success": 0,
                "alreadyComplete": 0,
                "skipped": 0,
                "failed": 0,
            },
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer)
    return 1


def main() -> int:
    overall_started = time.monotonic()
    started_at = now_text()
    dry_run = truthy("SFACG_DRY_RUN")

    print("=" * 56, flush=True)
    print("📚 {} | 独立维护版".format(TASK_NAME), flush=True)
    print("开始时间：{}".format(started_at), flush=True)
    print(
        "运行模式：{}".format("DRY_RUN（完全断网）" if dry_run else "LIVE"),
        flush=True,
    )
    print("=" * 56, flush=True)

    try:
        timeout = parse_timeout()
        accounts = load_accounts()
    except ValueError as exc:
        return finish_config_error(started_at, overall_started, dry_run, str(exc))

    log("账号数量：{}".format(len(accounts)))
    results: List[Dict[str, Any]] = []
    for index, account in enumerate(accounts, 1):
        results.append(run_account(index, account, dry_run, timeout))

    success_accounts = sum(1 for item in results if item["ok"])
    failed_accounts = len(results) - success_accounts
    task_totals = {"total": 0, "success": 0, "already": 0, "skipped": 0, "failed": 0}
    for item in results:
        for key in task_totals:
            task_totals[key] += item["stats"][key]

    if dry_run:
        final_status = "DRY-RUN"
        summary_status = "dry-run"
        exit_code = 0 if failed_accounts == 0 else 1
    elif failed_accounts == 0:
        final_status = "SUCCESS"
        summary_status = "success"
        exit_code = 0
    elif success_accounts == 0:
        final_status = "FAILURE"
        summary_status = "failure"
        exit_code = 1
    else:
        final_status = "PARTIAL_FAILURE"
        summary_status = "partial-failure"
        exit_code = 1

    account_outcome = "预演通过" if dry_run else "成功"
    account_line = f"账号统计：总数 {len(results)}，{account_outcome} {success_accounts}，失败 {failed_accounts}"
    task_line = (
        "子任务统计：总数 {total}，成功 {success}，已完成 {already}，跳过 {skipped}，失败 {failed}"
        .format(**task_totals)
    )
    body = f"{account_line}\n{task_line}\n状态：{final_status}"
    footer, _ = random_text(dry_run=dry_run)
    notify_state = send_notification(TASK_NAME, f"{body}\n{footer}", dry_run)
    finished_at = now_text()

    print("-" * 56, flush=True)
    print(account_line, flush=True)
    print(task_line, flush=True)
    print("总耗时：{:.2f}秒".format(time.monotonic() - overall_started), flush=True)
    print("完成时间：{}".format(finished_at), flush=True)
    print("通知状态：{}".format(notify_state), flush=True)
    print("最终状态：{}".format(final_status), flush=True)
    print_summary(
        {
            "status": summary_status,
            "mode": "dry-run" if dry_run else "live",
            "accounts": {
                "total": len(results),
                "success": success_accounts,
                "failed": failed_accounts,
            },
            "tasks": {
                "total": task_totals["total"],
                "success": task_totals["success"],
                "alreadyComplete": task_totals["already"],
                "skipped": task_totals["skipped"],
                "failed": task_totals["failed"],
            },
            "notification": notify_state,
            "startedAt": started_at,
            "finishedAt": finished_at,
        }
    )
    print(footer)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
