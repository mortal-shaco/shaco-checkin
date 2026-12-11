#!/usr/bin/env python3
# name: Loomy 每日积分签到
# cron: 41 8 * * *
# 来源: weiguang1017/loomy-daily-checkin, scripts/loomy_checkin.py
# 上游提交: 88df0cb23f95d664714fd941e5747da1f570af12
# SPDX-License-Identifier: MIT
# Copyright (c) weiguang1017/loomy-daily-checkin contributors
"""
Loomy 每日积分签到（first-login 幂等刷新）。仅依赖 Python 标准库。

LOOMY_TOKENS 必填：每个非空行一个账号，格式为 session 或 备注|session（仅在第一个 | 处分割）。
LOOMY_SESSION 可作为单账号或按行多账号的迁移别名。
在官方 Loomy 客户端登录后，从授权抓包中获取 loomyad.xunfei.cn 请求的 token 头或 Bearer session。

正式调用非官方积分接口前须设置 LOOMY_ACCEPT_UNOFFICIAL_API=1。
LOOMY_DRY_RUN=1 时完全断网、不写本地签到标记、不调用通知组件。
LOOMY_FORCE=1 忽略同日本地成功标记并强制请求。
LOOMY_CHECKIN_STATE_DIR 可自定义本地仅日期的签到标记目录。
LOOMY_TIMEOUT 请求超时秒数，默认 15。
LOOMY_USE_LOCAL_SESSION=1 时额外尝试读取本机客户端默认会话路径（青龙容器通常无此数据）。
QINGLONG_NOTIFY 与 QINGLONG_NOTIFY_SCRIPTS 控制青龙面板通知；QINGLONG_NOTIFY_DIR 指向 notify.py。
"""
# qinglong-notification-tasks: daily_checkin
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import datetime as dt
import hashlib
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_TITLE = "Loomy 每日积分签到"
CATALOG_ID = "9b833f879ad7f2eb"
SKILL_VERSION = "1.0.0-qinglong"
API_HOST = "loomyad.xunfei.cn"
FIRST_LOGIN_URL = "https://%s/api/v1/points/first-login" % API_HOST
SUCCESS_CODE = "000000"
AUTH_ERROR_CODES = frozenset({"020002", "100002"})
DEFAULT_TIMEOUT = 15.0
MAX_BODY_BYTES = 64 * 1024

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


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _now_local() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _stamp() -> str:
    return dt.datetime.now().strftime("%H:%M:%S")


def log_line(message: str) -> None:
    print(message, flush=True)


def log_stage(message: str) -> None:
    print("[%s] %s" % (_stamp(), message), flush=True)


class _SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_host: str) -> None:
        self.allowed_host = allowed_host

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urllib.parse.urlsplit(newurl).hostname or ""
        if host.lower() != self.allowed_host.lower():
            raise urllib.error.HTTPError(newurl, code, "cross-host redirect blocked", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def build_opener(allowed_host: str = API_HOST) -> urllib.request.OpenerDirector:
    context = ssl.create_default_context()
    return urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context),
        _SameHostRedirect(allowed_host),
    )


def request_first_login(
    token: str,
    timeout: float = DEFAULT_TIMEOUT,
    opener: Optional[urllib.request.OpenerDirector] = None,
) -> Tuple[int, Dict[str, Any]]:
    url = FIRST_LOGIN_URL
    host = urllib.parse.urlsplit(url).hostname or API_HOST
    payload = json.dumps({}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "token": token,
            "Authorization": "Bearer %s" % token,
            "User-Agent": "loomy-daily-checkin/%s" % SKILL_VERSION,
        },
    )
    opener = opener or build_opener(host)
    try:
        with opener.open(request, timeout=timeout) as response:
            body = response.read(MAX_BODY_BYTES)
            status = int(getattr(response, "status", 200))
    except urllib.error.HTTPError as error:
        body = b""
        try:
            body = error.read(MAX_BODY_BYTES)
        except Exception:
            pass
        status = int(error.code)
    parsed: Dict[str, Any] = {}
    if body:
        try:
            candidate = json.loads(body.decode("utf-8", errors="replace"))
            if isinstance(candidate, dict):
                parsed = candidate
        except ValueError:
            parsed = {}
    return status, parsed


def _daily_balance(payload: Dict[str, Any]) -> Optional[int]:
    data = payload.get("data")
    while isinstance(data, dict):
        if isinstance(data.get("dailyBalance"), (int, float)):
            return int(data["dailyBalance"])
        data = data.get("data")
    return None


def _identity_from_payload(payload: Dict[str, Any]) -> Optional[str]:
    data = payload.get("data")
    layers = [data] if isinstance(data, dict) else []
    if isinstance(data, dict):
        for key in ("user", "userInfo", "data"):
            if isinstance(data.get(key), dict):
                layers.append(data[key])
    for item in layers:
        if not isinstance(item, dict):
            continue
        for key in ("nickname", "username", "displayName", "userid", "uid"):
            value = item.get(key)
            if isinstance(value, (str, int)) and not isinstance(value, bool) and str(value).strip():
                return "%s=%s" % (key, value)
    return None


def classify(http_status: int, payload: Dict[str, Any]) -> Dict[str, Any]:
    code = str(payload.get("code") or "").strip()
    result: Dict[str, Any] = {"http_status": http_status}
    if code:
        result["code"] = code

    if http_status in (401, 403) or code in AUTH_ERROR_CODES:
        result.update(
            status="session_invalid",
            message="登录态失效，请在 Loomy 官方客户端重新登录后更新环境变量。",
        )
        return result
    if http_status == 429:
        result.update(status="service_rejected", message="请求过于频繁，已被限流。")
        return result
    if http_status >= 500:
        result.update(status="service_rejected", message="服务端暂时不可用，本次未确认到账。")
        return result
    if code == SUCCESS_CODE:
        balance = _daily_balance(payload)
        if balance is not None:
            result["daily_balance"] = balance
        result.update(status="checked_in", message="每日积分接口返回成功。")
        return result
    result.update(status="unknown_result", message="响应未包含可识别的成功标识。")
    return result


def _extract_token(raw: str) -> Optional[str]:
    raw = (raw or "").strip()
    if not raw:
        return None
    if not raw.startswith("{") and not raw.startswith("["):
        return raw if len(raw) > 8 else None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    for key in ("session", "token", "access_token", "sessionToken"):
        value = data.get(key)
        if isinstance(value, str) and len(value.strip()) > 8:
            return value.strip()
    return None


def default_session_paths() -> List[Path]:
    home = Path.home()
    paths: List[Path] = []
    import platform

    system = platform.system()
    if system == "Darwin":
        paths.append(home / "Library" / "Application Support" / "loomy" / "auth-session.json")
        paths.append(home / ".loomy" / "auth-session.json")
    elif system == "Windows":
        for env in ("APPDATA", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                paths.append(Path(base) / "loomy" / "auth-session.json")
    else:
        paths.append(home / ".config" / "loomy" / "auth-session.json")
        paths.append(home / ".loomy" / "auth-session.json")
    return paths


def state_dir() -> Path:
    raw = os.environ.get("LOOMY_CHECKIN_STATE_DIR")
    return Path(raw).expanduser() if raw else Path.home() / ".cache" / "loomy-daily-checkin"


def marker_path(account_key: str) -> Path:
    digest = hashlib.sha256(account_key.encode("utf-8")).hexdigest()[:16]
    return state_dir() / ("marker-%s.json" % digest)


def read_marker(account_key: str) -> Dict[str, Any]:
    path = marker_path(account_key)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_marker(account_key: str, day: str, dry_run: bool) -> None:
    if dry_run:
        return
    directory = state_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        path = marker_path(account_key)
        path.write_text(json.dumps({"date": day}, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError:
        pass


SECRETS: List[str] = []


def redact(text: str) -> str:
    out = str(text)
    for secret in sorted(SECRETS, key=len, reverse=True):
        if secret:
            out = out.replace(secret, "[凭据已隐藏]")
    return re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", out)


def parse_accounts_from_raw(raw: str) -> List[Dict[str, Any]]:
    accounts: List[Dict[str, Any]] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        note, token = (line.split("|", 1) + [""])[:2] if "|" in line else ("", line)
        token = token.strip()
        note = note.strip()
        if token:
            SECRETS.append(token)
        valid = bool(token) and "\n" not in token and "\r" not in token and len(token) > 8
        accounts.append({"note": note, "token": token, "valid": valid, "key": token or line})
    return accounts


def load_accounts() -> List[Dict[str, Any]]:
    accounts: List[Dict[str, Any]] = []
    tokens_raw = os.environ.get("LOOMY_TOKENS", "").strip()
    session_raw = os.environ.get("LOOMY_SESSION", "").strip()
    raw = tokens_raw or session_raw
    if raw:
        return parse_accounts_from_raw(raw)

    session_file = os.environ.get("LOOMY_SESSION_FILE", "").strip()
    if session_file:
        path = Path(session_file).expanduser()
        if path.is_file():
            try:
                token = _extract_token(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                token = None
            if token:
                SECRETS.append(token)
                accounts.append({"note": "文件", "token": token, "valid": True, "key": token})
        return accounts

    if _env_truthy("LOOMY_USE_LOCAL_SESSION"):
        for path in default_session_paths():
            if not path.is_file():
                continue
            try:
                token = _extract_token(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            if token:
                SECRETS.append(token)
                accounts.append({"note": "本机会话", "token": token, "valid": True, "key": token})
                break
    return accounts


def notify_listed(script_path: Path) -> bool:
    listing = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "").strip()
    if not listing:
        return True
    if listing in {"*", "all"}:
        return True
    tokens = re.split(r"[,;\s]+", listing)
    name = script_path.name
    stem = script_path.stem
    for item in tokens:
        item = item.strip()
        if not item:
            continue
        if item == CATALOG_ID or item == name or item == stem:
            return True
        if "*" in item or "?" in item:
            import fnmatch

            if fnmatch.fnmatch(name, item) or fnmatch.fnmatch(stem, item):
                return True
    return False


def notify_enabled() -> bool:
    value = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in {"0", "false", "no", "off"}:
        return False
    if value in {"1", "true", "yes", "on"}:
        return True
    script = Path(__file__).resolve()
    return notify_listed(script)


def try_qlapi_notify(title: str, content: str) -> bool:
    snippet = """
try:
    import QLAPI
except ImportError:
    sys.exit(2)
try:
    QLAPI.systemNotify(%s, %s)
except Exception:
    sys.exit(1)
sys.exit(0)
""" % (json.dumps(title, ensure_ascii=False), json.dumps(content, ensure_ascii=False))
    try:
        result = subprocess.run(
            [sys.executable, "-c", snippet],
            timeout=30,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except Exception:
        return False


def try_notify_py(title: str, content: str) -> bool:
    program = """import sys, importlib.util
try:
    import notify
    r = notify.send(sys.argv[2], sys.argv[3])
except ImportError:
    spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    r = mod.send(sys.argv[2], sys.argv[3])
sys.exit(1 if r is False else 0)
"""
    dirs = [
        os.environ.get("QINGLONG_NOTIFY_DIR", ""),
        "/ql/data/scripts",
        "/ql/scripts",
    ]
    paths = [""] + [str(Path(d) / "notify.py") for d in dirs if d and (Path(d) / "notify.py").is_file()]
    for path in paths:
        try:
            result = subprocess.run(
                [sys.executable, "-c", program, path, title, content],
                timeout=30,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        except Exception:
            continue
    return False


def deliver_notification(title: str, body: str, dry_run: bool) -> str:
    if not notify_enabled():
        return "已关闭"
    if dry_run:
        return "断网预演未发送"
    if try_qlapi_notify(title, body):
        return "已发送"
    if try_notify_py(title, body):
        return "已发送"
    return "不可用"


def run_account_checkin(
    index: int,
    total: int,
    account: Dict[str, Any],
    *,
    dry_run: bool,
    force: bool,
    consent: bool,
    timeout: float,
    today: str,
) -> Dict[str, Any]:
    label = account.get("note") or ("账号%d" % index)
    outcome = {
        "index": index,
        "label": label,
        "task": "daily_checkin",
        "status": "failed",
        "detail": "",
    }
    log_line("==== 账号 %d/%d 开始 ====" % (index, total))
    started = time.monotonic()

    if not account.get("valid"):
        outcome["detail"] = "凭据行无效或过短"
        log_stage("❌ 阶段 1 每日积分：配置错误")
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return outcome

    token = account["token"]
    key = account["key"]

    if not consent and not dry_run:
        outcome["status"] = "skipped"
        outcome["detail"] = "未设置 LOOMY_ACCEPT_UNOFFICIAL_API=1"
        log_stage("⏭️ 阶段 1 每日积分：未确认非官方接口风险")
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return outcome

    if not force and read_marker(key).get("date") == today and not dry_run:
        outcome["status"] = "already_complete"
        outcome["detail"] = "本地记录显示今日已成功"
        log_stage("☑️ 阶段 1 每日积分：今日已完成（本地标记）")
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return outcome

    if dry_run:
        outcome["status"] = "skipped"
        outcome["detail"] = "断网预演通过"
        log_stage("⏭️ 阶段 1 每日积分：断网预演，未发请求")
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return outcome

    log_stage("▶️ 阶段 1 每日积分：请求开始")
    try:
        http_status, payload = request_first_login(token=token, timeout=timeout)
    except (urllib.error.URLError, ssl.SSLError, OSError) as error:
        outcome["detail"] = "网络错误：%s" % type(error).__name__
        log_stage("❌ 阶段 1 每日积分：网络失败，耗时 %.2f 秒" % (time.monotonic() - started))
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return outcome

    result = classify(http_status, payload)
    identity = _identity_from_payload(payload)
    if identity:
        log_stage("📌 身份核验 %s" % identity)

    status = result.get("status")
    if status == "checked_in":
        write_marker(key, today, dry_run=False)
        balance = result.get("daily_balance")
        detail = "签到成功"
        if balance is not None:
            detail += "，当日积分余额 %s" % balance
        outcome["status"] = "success"
        outcome["detail"] = detail
        log_stage("✅ 阶段 1 每日积分：%s，耗时 %.2f 秒" % (detail, time.monotonic() - started))
    elif status == "session_invalid":
        outcome["detail"] = result.get("message", "登录态失效")
        log_stage("❌ 阶段 1 每日积分：登录态失效，耗时 %.2f 秒" % (time.monotonic() - started))
    elif status == "service_rejected":
        outcome["detail"] = result.get("message", "服务拒绝")
        log_stage("❌ 阶段 1 每日积分：服务拒绝，耗时 %.2f 秒" % (time.monotonic() - started))
    else:
        outcome["detail"] = result.get("message", "未知响应")
        log_stage("❌ 阶段 1 每日积分：未确认成功，耗时 %.2f 秒" % (time.monotonic() - started))

    log_line("==== 账号 %d/%d 完成 ====" % (index, total))
    return outcome


def build_notification_body(
    accounts_total: int,
    task_details: Dict[str, Dict[str, int]],
    account_lines: List[str],
    footer: str,
) -> str:
    lines = ["账号统计：共 %d 个" % accounts_total]
    for name, counts in task_details.items():
        lines.append(
            "%s — 成功 %d，已完成 %d，跳过 %d，失败 %d"
            % (
                name,
                counts.get("success", 0),
                counts.get("already_complete", 0),
                counts.get("skipped", 0),
                counts.get("failed", 0),
            )
        )
    lines.extend(account_lines)
    lines.append(footer)
    return "\n".join(lines)


def main() -> int:
    dry_run = _env_truthy("LOOMY_DRY_RUN")
    force = _env_truthy("LOOMY_FORCE")
    consent = _env_truthy("LOOMY_ACCEPT_UNOFFICIAL_API")
    try:
        timeout = float(os.environ.get("LOOMY_TIMEOUT", str(DEFAULT_TIMEOUT)))
    except ValueError:
        timeout = DEFAULT_TIMEOUT
    timeout = max(1.0, min(timeout, 120.0))

    started_wall = _now_local()
    run_mode = "断网预演" if dry_run else "正式执行"
    today = dt.date.today().isoformat()

    log_line("==== %s 开始 ====" % SCRIPT_TITLE)
    log_line("开始时间：%s" % started_wall)
    log_line("运行模式：%s" % run_mode)

    accounts = load_accounts()
    log_line("账号数量：%d" % len(accounts))

    task_details: Dict[str, Dict[str, int]] = {
        "daily_checkin": dict(success=0, already_complete=0, skipped=0, failed=0),
    }
    account_summaries: List[str] = []
    account_failures = 0
    config_error = False

    if not accounts:
        config_error = True
        account_failures = 1
        task_details["daily_checkin"]["failed"] = 1
        log_stage("❌ 未配置 LOOMY_TOKENS 或 LOOMY_SESSION")
    elif not any(a.get("valid") for a in accounts):
        config_error = True
        account_failures = len(accounts)
        task_details["daily_checkin"]["failed"] = len(accounts)
        log_stage("❌ 所有账号行均无效")

    total = len(accounts)
    for index, account in enumerate(accounts, 1):
        if config_error:
            task_details["daily_checkin"]["failed"] += 1
            account_failures += 1
            account_summaries.append("账号%d：配置错误" % index)
            continue
        result = run_account_checkin(
            index,
            total,
            account,
            dry_run=dry_run,
            force=force,
            consent=consent,
            timeout=timeout,
            today=today,
        )
        status_key = result["status"]
        if status_key == "success":
            task_details["daily_checkin"]["success"] += 1
        elif status_key == "already_complete":
            task_details["daily_checkin"]["already_complete"] += 1
        elif status_key == "skipped":
            task_details["daily_checkin"]["skipped"] += 1
        else:
            task_details["daily_checkin"]["failed"] += 1
            account_failures += 1
        account_summaries.append(
            "账号%d：%s（%s）" % (index, status_key, redact(result.get("detail", "")))
        )

    task_total = sum(task_details["daily_checkin"].values())

    finish_wall = _now_local()
    if dry_run:
        final_status = "断网预演"
    elif config_error:
        final_status = "配置错误"
    elif account_failures and account_failures < max(total, 1):
        final_status = "部分失败"
    elif account_failures:
        final_status = "失败"
    else:
        final_status = "成功"

    log_line("📊 === 汇总统计 ===")
    log_line(
        "任务统计 · 总数：%d · ✅ 成功：%d · ☑️ 已完成：%d · ⏭️ 跳过：%d · ❌ 失败：%d"
        % (
            task_total,
            task_details["daily_checkin"]["success"],
            task_details["daily_checkin"]["already_complete"],
            task_details["daily_checkin"]["skipped"],
            task_details["daily_checkin"]["failed"],
        )
    )
    log_line("账号统计 · 总数：%d · ❌ 失败：%d" % (total, account_failures))
    log_line("完成时间：%s" % finish_wall)

    footer, _ = random_text(dry_run=dry_run)

    notify_body = build_notification_body(total, task_details, account_summaries, footer)
    notify_status = deliver_notification(SCRIPT_TITLE, notify_body, dry_run)
    log_line("最终状态：%s" % (final_status if not dry_run else "断网预演"))
    log_line("通知状态：%s" % notify_status)

    if dry_run and not config_error:
        exit_code = 0
        summary_status = "dry-run"
    elif config_error:
        exit_code = 1
        summary_status = "configuration-error"
    elif account_failures:
        exit_code = 1
        summary_status = "partial-failure" if account_failures < total else "failure"
    else:
        exit_code = 0
        summary_status = "success"

    task_summary = {
        "status": summary_status,
        "mode": "dry-run" if dry_run else "live",
        "accountCount": total,
        "task_details": task_details,
        "notification": notify_status,
        "finishTime": finish_wall,
        "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(task_summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())