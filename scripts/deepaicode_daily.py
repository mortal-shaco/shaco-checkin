#!/usr/bin/env python3
# name: DeepAI Code 每日 Theos 额度
# cron: 15 13 * * *
# SPDX-License-Identifier: MIT
# Source: L0NE-6/DeepAICode-Daily (deepaicode_daily.py)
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
"""触发并核验 DeepAI Code 每日 Theos 额度。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import fnmatch
import hashlib
import http.client
import json
import math
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

NAME = "DeepAI Code 每日 Theos 额度"
PROVIDER = "deepaicode"
CATALOG_ID = "1371cb769ebb603d"
DEFAULT_BASE_URL = "https://api.deepai.org"
KEYS_ENV = "DEEPAI_API_KEYS"
KEY_ENV = "DEEPAI_API_KEY"
MACHINE_ENV = "DEEPAI_MACHINE_ID"
DRY_RUN_ENV = "DEEPAI_DRY_RUN"
THEOS_PATH = "/deepai_code/theos"
REQUEST_TIMEOUT = 20
RESPONSE_LIMIT = 64 * 1024
USER_AGENT = "L0NE-6-deepaicode-daily/1.0"
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "already": "☑️", "skipped": "⏭️", "failure": "❌"}
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")
PHONE = re.compile(r"(?<![0-9])(?:\+?86[ -]?)?1[0-9]{10}(?![0-9])")
MESSAGES = {
    "GRANT_ACTIVE": "额度有效，已建立刷新时间基线",
    "ALREADY_GRANTED": "额度有效，刷新时间与本地基线一致",
    "CLAIMED": "额度有效，已进入新的刷新周期",
    "INACTIVE": "账号未启用每日额度",
    "GRANT_PENDING": "发放额度未大于零",
    "AUTH_EXPIRED": "认证失败或接口返回重定向",
    "INELIGIBLE": "服务提示今日重启签到次数已达上限",
    "LANE_UNSUPPORTED": "服务不支持当前通道版本",
    "RATE_LIMITED": "服务限制请求频率",
    "HTTP_ERROR": "接口返回非成功状态",
    "NETWORK_ERROR": "连接失败或请求超时",
    "INVALID_JSON": "接口返回的内容无法解析为 JSON",
    "INVALID_RESPONSE": "接口返回的内容超过限制或结构无效",
    "STATUS_UNRECOGNIZED": "接口返回的额度字段无效",
    "STALE_REFRESH": "接口刷新时间早于本地已核验的基线",
    "STATE_ERROR": "额度已核验，但无法更新本地刷新时间基线",
    "UNEXPECTED_ERROR": "账号处理发生异常",
    "DRY_RUN": "离线配置校验通过，已跳过额度请求和基线写入",
}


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


class ConfigError(ValueError):
    pass


class APIError(RuntimeError):
    def __init__(self, result, http_status=None):
        super().__init__(result)
        self.result = result
        self.http_status = http_status


@dataclass(frozen=True)
class Account:
    note: str
    api_key: str = field(repr=False)


@dataclass(frozen=True)
class HTTPResponse:
    status_code: int
    body: bytes = field(repr=False)

    def json(self):
        return json.loads(self.body)


class Session:
    def get(self, url, *, headers, timeout, allow_redirects):
        target = urlsplit(url)
        if target.scheme != "https" or allow_redirects:
            raise ValueError("HTTPS required")
        connection = http.client.HTTPSConnection(target.hostname, target.port, timeout=timeout)
        try:
            connection.request("GET", target.path, headers=headers)
            response = connection.getresponse()
            # Only authentication errors use an error body for known business classification.
            if 200 <= response.status < 300 or response.status in (401, 403):
                body = response.read(RESPONSE_LIMIT + 1)
                if len(body) > RESPONSE_LIMIT:
                    raise APIError("INVALID_RESPONSE", response.status)
            else:
                body = b""
            return HTTPResponse(response.status, body)
        finally:
            connection.close()


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True), flush=True)


def _safe_label(raw, index):
    text = " ".join(CONTROL.sub(" ", raw).split())
    if re.fullmatch(r"1[0-9]{10}", text):
        return text[:3] + "****" + text[-4:]
    return PHONE.sub("[已隐藏]", text)[:64] or f"account_{index}"


def load_accounts(env):
    raw = env.get(KEYS_ENV, "").strip()
    if raw:
        accounts = []
        for index, line in enumerate((line for line in raw.split("\n") if line.strip()), 1):
            label, delimiter, value = line.partition("|")
            accounts.append(Account(_safe_label(label if delimiter else "", index),
                                    (value if delimiter else line).strip()))
        return accounts
    key = env.get(KEY_ENV, "").strip()
    if not key:
        raise ConfigError("请配置 DEEPAI_API_KEYS 或 DEEPAI_API_KEY")
    return [Account("account_1", key)]


def _valid_key(key):
    if not key or CONTROL.search(key):
        return False
    try:
        key.encode("latin-1")
    except UnicodeEncodeError:
        return False
    return True


def resolve_base_url(env):
    value = env.get("DEEPAI_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    try:
        parts = urlsplit(value)
        parts.port
        if (parts.scheme == "https" and parts.hostname
                and parts.password is None and parts.username is None
                and not any(char.isspace() for char in value)
                and not CONTROL.search(value)
                and not any(char in value for char in ("?", "#", "\\"))):
            return value
    except ValueError:
        pass
    raise ConfigError("DEEPAI_BASE_URL 须为不含凭据、查询或片段的 HTTPS 地址")


def resolve_lane(env):
    lane = (env.get("DEEPAI_LANE_VERSION", "").strip() or "4")
    if not re.fullmatch(r"[0-9]+", lane):
        raise ConfigError("DEEPAI_LANE_VERSION 须为数字")
    return lane


def detect_machine_id(env):
    override = env.get(MACHINE_ENV, "").strip()
    if override:
        return override
    system = platform.system()
    if system == "Windows":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                value = str(winreg.QueryValueEx(key, "MachineGuid")[0]).strip()
                if value:
                    return value
        except OSError:
            pass
    elif system == "Darwin":
        try:
            response = subprocess.run(
                ["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                capture_output=True, text=True, timeout=8, check=False,
            )
            match = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', response.stdout)
            if match:
                return match.group(1)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            pass
    else:
        for path in ("/sys/class/dmi/id/product_uuid", "/etc/machine-id"):
            try:
                value = Path(path).read_text(encoding="utf-8").strip()
                if value:
                    return value
            except (OSError, UnicodeError):
                continue
    raise ConfigError("无法读取本机设备标识，请配置 DEEPAI_MACHINE_ID")


def machine_header(machine_id):
    normalized = re.sub(r"\s+", "", machine_id).lower()
    if not normalized:
        raise ConfigError("DEEPAI_MACHINE_ID 为空")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _restart_limit(response):
    pattern = r"restarted its check-in|too many times"
    try:
        body = response.json()
    except (ValueError, UnicodeError):
        body = response.body.decode("utf-8", errors="replace")
    if isinstance(body, str):
        return bool(re.search(pattern, body, re.I))
    if not isinstance(body, dict):
        return False
    error = body.get("error")
    if isinstance(error, dict):
        error = error.get("message") or error.get("code")
    return any(
        isinstance(value, str) and re.search(pattern, value, re.I)
        for value in (error, body.get("message"), body.get("msg"), body.get("detail"))
    )


def request_theos(session, base_url, account, *, lane, machine_fp, instance_id):
    try:
        response = session.get(
            base_url + THEOS_PATH,
            headers={
                "Accept": "application/json",
                "User-Agent": USER_AGENT,
                "Api-Key": account.api_key,
                "X-DeepAI-Code-Theos": lane,
                "X-DeepAI-Code-Instance": instance_id,
                "X-DeepAI-Code-Machine": machine_fp,
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
    except (OSError, http.client.HTTPException):
        raise APIError("NETWORK_ERROR") from None
    status = response.status_code
    if 300 <= status < 400 or status in (401, 403):
        result = ("INELIGIBLE" if status in (401, 403) and _restart_limit(response)
                  else "AUTH_EXPIRED")
        raise APIError(result, status)
    if status == 426:
        raise APIError("LANE_UNSUPPORTED", status)
    if status == 429:
        raise APIError("RATE_LIMITED", status)
    if not 200 <= status < 300:
        raise APIError("HTTP_ERROR", status)
    try:
        payload = response.json()
    except (ValueError, UnicodeError):
        raise APIError("INVALID_JSON", status) from None
    if not isinstance(payload, dict):
        raise APIError("INVALID_RESPONSE", status)
    return payload, status


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def _refresh_timestamp(value):
    if not isinstance(value, str):
        return None
    text = value.strip()
    match = re.fullmatch(
        r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
        r"(?:\.([0-9]{1,9}))?(Z|[+-][0-9]{2}:[0-9]{2})", text,
    )
    if not match:
        return None
    try:
        date, fraction, offset = match.groups()
        offset = "+00:00" if offset == "Z" else offset
        if int(offset[1:3]) > 23 or int(offset[4:]) > 59:
            return None
        instant = datetime.fromisoformat(date + offset).astimezone(timezone.utc)
        return instant, (fraction or "").ljust(9, "0")
    except (OverflowError, ValueError):
        return None


def parse_allowance(payload, status):
    enabled = payload.get("enabled")
    granted = _number(payload.get("granted"))
    balance = _number(payload.get("balance"))
    refresh_at = payload.get("refresh_at")
    if (not isinstance(enabled, bool) or granted is None or balance is None
            or balance < 0 or _refresh_timestamp(refresh_at) is None):
        raise APIError("STATUS_UNRECOGNIZED", status)
    lane = payload.get("lane_version")
    if type(lane) not in (str, int) or not re.fullmatch(r"[0-9]{1,8}", str(lane)):
        lane = None
    return {"enabled": enabled, "granted": granted, "balance": balance,
            "refresh_at": refresh_at.strip(), "lane_version": lane}


def resolve_state_path(env):
    configured = env.get("DEEPAI_STATE_FILE", "").strip()
    return Path(configured).expanduser() if configured else Path.home() / ".deepai-code-daily-state.json"


def load_state(path):
    try:
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
    except (FileNotFoundError, ValueError):
        return {}
    if not isinstance(payload, dict) or not isinstance(payload.get("accounts"), dict):
        return {}
    return payload["accounts"]


def _save_state(path, accounts):
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".deepai-state-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "accounts": accounts}, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def update_state(path, account, allowance):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Lock a separate file so the lock remains valid after replacing the state file.
    lock = path.with_name(path.name + ".lock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(lock, flags, 0o600), "r+b") as handle:
        deadline = time.monotonic() + 5
        if os.name == "nt":
            import msvcrt

            def take_lock():
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            def take_lock():
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            try:
                take_lock()
                break
            except (BlockingIOError, PermissionError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        if path.is_symlink():
            raise OSError("unsafe state path")
        accounts = load_state(path)
        state_id = hashlib.sha256(account.api_key.encode("utf-8")).hexdigest()
        previous = accounts.get(state_id)
        previous = previous.get("refresh_at") if isinstance(previous, dict) else None
        before = _refresh_timestamp(previous)
        current = _refresh_timestamp(allowance["refresh_at"])
        if before is not None and current < before:
            return "STALE_REFRESH", previous.strip()
        if before == current:
            return "ALREADY_GRANTED", previous.strip()
        accounts[state_id] = {
            "refresh_at": allowance["refresh_at"], "granted": allowance["granted"],
            "balance": allowance["balance"],
            "observed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        _save_state(path, accounts)
        if before is None:
            return "GRANT_ACTIVE", None
        return "CLAIMED", previous.strip()


def _result(account, result, *, message=None, http_status=None, allowance=None,
            previous_refresh_at=None):
    allowance = allowance or {}
    return {
        "account": account.note, "provider": PROVIDER, "result": result,
        "ok": result in ("CLAIMED", "GRANT_ACTIVE", "ALREADY_GRANTED", "DRY_RUN"),
        "message": message or MESSAGES[result], "http_status": http_status,
        "enabled": allowance.get("enabled"), "granted": allowance.get("granted"),
        "balance": allowance.get("balance"), "refresh_at": allowance.get("refresh_at"),
        "previous_refresh_at": previous_refresh_at, "lane_version": allowance.get("lane_version"),
        "claimed": result == "CLAIMED",
    }


def _official_identity(payload, secrets):
    for record in (payload, payload.get("account"), payload.get("user"), payload.get("profile")):
        if not isinstance(record, dict):
            continue
        for key in ("nickname", "username", "display_name", "displayName", "public_uid", "uid"):
            value = record.get(key)
            if (isinstance(value, str) and value.strip()) or type(value) is int:
                text = str(value)
                if (len(text) <= 256 and not CONTROL.search(text) and not PHONE.search(text)
                        and not any(secret and secret in text for secret in secrets)
                        and not re.search(r"(?:cookie|token|session|api[-_ ]?key)\s*[:=]", text, re.I)):
                    return value
    return None


def check_account(account, *, base_url, lane, machine_fp, instance_id, state_path,
                  session_factory=Session, secrets=()):
    session = None
    allowance = None
    status = None
    identity = None
    previous = None
    try:
        session = session_factory()
        payload, status = request_theos(
            session, base_url, account, lane=lane, machine_fp=machine_fp, instance_id=instance_id,
        )
        identity = _official_identity(payload, (*secrets, account.api_key, machine_fp, instance_id))
        allowance = parse_allowance(payload, status)
        if not allowance["enabled"]:
            code = "INACTIVE"
        elif allowance["granted"] <= 0:
            code = "GRANT_PENDING"
        else:
            try:
                code, previous = update_state(state_path, account, allowance)
            except (OSError, ValueError):
                code = "STATE_ERROR"
    except APIError as exc:
        code, status = exc.result, exc.http_status
    except Exception:
        code = "UNEXPECTED_ERROR"
    finally:
        close = getattr(session, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
    result = _result(account, code, http_status=status, allowance=allowance,
                     previous_refresh_at=previous)
    if identity is not None:
        result["identity"] = identity
    return result


def build_summary(results):
    success = sum(result["ok"] for result in results)
    return {
        "provider": PROVIDER, "accounts": len(results), "success": success,
        "failed": len(results) - success,
        "claimed_now": sum(result["result"] == "CLAIMED" for result in results),
        "already_granted": sum(result["result"] == "ALREADY_GRANTED" for result in results),
        "results": results,
    }


def _log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def _counts(results):
    already = sum(item["result"] == "ALREADY_GRANTED" for item in results)
    skipped = sum(item["result"] == "DRY_RUN" for item in results)
    failed = sum(not item["ok"] for item in results)
    return {"total": len(results), "success": len(results) - already - skipped - failed,
            "already": already, "skipped": skipped, "failed": failed}


def _statistics(counts):
    return (f"任务 {counts['total']}，成功 {counts['success']}，已完成 {counts['already']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}")


def _notify_selected(env):
    value = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in OFF:
        return False
    selectors = env.get("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return value in ON  # 此新任务未列入默认自动通知名单。
    script = Path(__file__)
    relative = script.as_posix().rpartition("/scripts/")[2]
    names = (CATALOG_ID, script.name, relative, "deepaicode_daily.py")
    return any(fnmatch.fnmatchcase(name, pattern)
               for pattern in re.split(r"[,;\s]+", selectors) if pattern
               for name in names)


def _notify(env, body, dry_run):
    if not _notify_selected(env):
        return "未启用"
    if dry_run:
        return "离线预演，已生成通知摘要"
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if env.get("QINGLONG_NOTIFY_DIR"):
        directories.insert(0, Path(env["QINGLONG_NOTIFY_DIR"]))
    python_helper = """
import importlib.util
import sys
from pathlib import Path

location, script_dir, title, body = sys.argv[1:]
try:
    if location:
        sys.path.insert(0, str(Path(location).parent))
        spec = importlib.util.spec_from_file_location("notify", location)
        notify = importlib.util.module_from_spec(spec)
        sys.modules["notify"] = notify
        spec.loader.exec_module(notify)
    else:
        sys.path.insert(0, script_dir)
        import notify
    send = notify.send
    if not callable(send):
        sys.exit(3)
except Exception:
    sys.exit(3)
sys.exit(1 if send(title, body) is False else 0)
"""
    python_paths = [directory / "notify.py" for directory in directories]
    javascript_paths = [directory / "sendNotify.js" for directory in directories]
    commands = [
        [sys.executable, "-B", "-c", python_helper, location, str(Path(__file__).resolve().parent)]
        for location in ["", *(str(path.resolve()) for path in python_paths if path.is_file())]
    ]
    commands.extend(
        ["node", "-e",
         "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],"
         "process.argv[3])).then(r=>{if(r===false)process.exitCode=1})"
         ".catch(()=>{process.exitCode=1})", str(path.resolve())]
        for path in javascript_paths if path.is_file()
    )
    helper_env = {name: value for name, value in env.items() if not name.startswith("DEEPAI_")}
    for command in commands:
        try:
            process = subprocess.run(
                [*command, NAME, body], env=helper_env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=30, check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.SubprocessError):
            return "发送失败"
        if process.returncode != 3:
            return "已发送" if process.returncode == 0 else "发送失败"
    return "未找到通知组件"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigError("命令行参数无效，请用 --help 查看用法")


def main(argv=None, *, env=None, session_factory=Session, output=emit):
    env = os.environ if env is None else env
    dry_setting = env.get(DRY_RUN_ENV, "").strip().lower()
    dry_run = dry_setting not in OFF and bool(dry_setting)
    started = time.monotonic()
    mode = "dry-run" if dry_run else "live"
    print(f"========== {NAME} ==========", flush=True)
    _log(f"开始时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}，模式 {mode}")
    _log("阶段 1 · 读取配置")
    accounts = []
    results = []
    config_result = None
    try:
        parser = Parser(description=NAME)
        parser.add_argument("--only", type=int, default=0, help="仅运行指定的账号序号，从 1 开始")
        args = parser.parse_args(argv)
        accounts = load_accounts(env)
        configured_accounts = accounts
        if dry_setting and dry_setting not in ON | OFF:
            raise ConfigError("DEEPAI_DRY_RUN 须为 1 或 0 等布尔开关值")
        first_index = 1
        if args.only:
            if not 1 <= args.only <= len(accounts):
                raise ConfigError("--only 超出已配置的账号范围")
            first_index = args.only
            accounts = [accounts[args.only - 1]]
        base_url = resolve_base_url(env)
        lane = resolve_lane(env)
        state_path = resolve_state_path(env)
        machine_id = env.get(MACHINE_ENV, "").strip() if dry_run else detect_machine_id(env)
        machine_fp = machine_header(machine_id) if machine_id else ""
    except (ConfigError, OSError, RuntimeError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ConfigError) else "无法解析运行配置"
        _log(f"❌ 阶段 1 · 配置错误，账号 {len(accounts)}，耗时 {time.monotonic() - started:.2f} 秒。{reason}")
        config_result = _result(Account("config", ""), "CONFIG_ERROR", message=reason)
        output(config_result)
    else:
        secrets = tuple(set(filter(None, (
            machine_id, machine_fp, env.get(KEY_ENV, ""),
            *(account.api_key for account in configured_accounts),
        ))))
        _log(f"✅ 阶段 1 · 账号 {len(accounts)}，耗时 {time.monotonic() - started:.2f} 秒")
        instance_id = "" if dry_run else os.urandom(16).hex()
        for index, account in enumerate(accounts, first_index):
            step_started = time.monotonic()
            _log(f"阶段 2 · 账号 {index} · 核验 Theos 额度")
            if any(secret in account.note for secret in (*secrets, instance_id) if secret):
                account = Account(f"account_{index}", account.api_key)
            if not _valid_key(account.api_key):
                result = _result(account, "CONFIG_ERROR", message="API Key 为空或含无效字符")
            elif dry_run:
                result = _result(account, "DRY_RUN")
            else:
                result = check_account(
                    account, base_url=base_url, lane=lane, machine_fp=machine_fp,
                    instance_id=instance_id, state_path=state_path, session_factory=session_factory,
                    secrets=secrets,
                )
            counts = _counts([result])
            icon = ICONS["failure" if counts["failed"] else "skipped" if counts["skipped"]
                         else "already" if counts["already"] else "success"]
            identity = f"，身份 {result['identity']}" if "identity" in result else ""
            http = f"，HTTP {result['http_status']}" if result["http_status"] else ""
            allowance = ""
            if result["granted"] is not None:
                allowance = (f"，发放 {result['granted']}，余额 {result['balance']}"
                             f"，刷新时间 {result['refresh_at']}")
            _log(f"{icon} 账号 {index}{identity} · {result['result']} · {result['message']}{http}{allowance}")
            _log(f"账号 {index} · {_statistics(counts)}，耗时 {time.monotonic() - step_started:.2f} 秒")
            output(result)
            results.append(result)

    legacy_summary = build_summary([config_result] if config_result else results)
    successful = sum(result["ok"] for result in results)
    failed = len(accounts) - successful
    if config_result or all(result["result"] == "CONFIG_ERROR" for result in results):
        status, exit_code = "configuration-error", 2
    elif failed:
        status, exit_code = ("partial-failure" if successful else "failure"), 1
    else:
        status, exit_code = ("dry-run" if dry_run else "success"), 0
    status_text = {
        "configuration-error": "配置错误", "partial-failure": "部分失败",
        "failure": "失败", "dry-run": "离线预演通过", "success": "成功",
    }[status]
    stages = _counts(results)
    body = (f"状态 {status_text}，模式 {mode}。账号总数 {len(accounts)}，"
            f"成功 {successful}，失败 {failed}。{_statistics(stages)}。")
    notification_started = time.monotonic()
    _log("阶段 3 · 任务汇总与通知")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    try:
        notification = _notify(env, (body + "\n" + _ql_run_footer), dry_run)
    except Exception:
        notification = "发送失败"
    elapsed = round(time.monotonic() - started, 3)
    print("-" * 46, flush=True)
    _log(body)
    _log(f"通知 {notification}，阶段耗时 {time.monotonic() - notification_started:.2f} 秒")
    _log(f"完成时间 {datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}，"
         f"总耗时 {elapsed:.2f} 秒，最终状态 {status_text}")
    output(legacy_summary)
    print("TASK_SUMMARY=" + json.dumps({
        "provider": PROVIDER, "status": status, "mode": mode, "accounts": len(accounts),
        "success": successful, "failed": failed, "tasks": stages, "exit_code": exit_code,
        "duration_seconds": elapsed, "notification": notification,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
