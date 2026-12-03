# name: 有道云笔记每日空间奖励
# cron: 55 0 * * *
"""独立维护版；来源 Sitoi/dailycheckin dailycheckin/youdao/main.py，
以及 lizhixu/ql-script-hub 的 youdao.py。
上游提交：135cc236e59ac4f14bcddc44acb3cbb3ed6010b5、
ac591a320092dcaeaf236b7c2b6acfd28981e589；均为 MIT。
YOUDAO_COOKIE：网页 note.youdao.com 登录后，从开发者工具 Network 中复制
发往 note.youdao.com 请求的完整 Cookie 请求头（不含 Cookie: 前缀）。
每行一个账号；分号分隔 Cookie 字段，字段只在第一个等号处分割。
默认依次同步奖励、签到、领取三次广告空间奖励；会改变账号空间额度。
YOUDAO_AD_REWARDS=0 可关闭三次广告奖励；默认 1 保留原动作。
YOUDAO_DRY_RUN=1 完全断网预演，通知也只模拟；不验证真实凭据。
QINGLONG_NOTIFY=0 关闭通知；可用 QINGLONG_NOTIFY_DIR 指定青龙通知目录。
兼容 DAILY_ACCOUNTS 中 YOUDAO|Cookie 和 YOUDAO|{"cookie":"Cookie"}。
迁移账号沿用 ad_count（0 至 3，默认 0）和 DAILY_DRY_RUN=1。
专用任务保留 00:55。如要使用原聚合有道时段，只将此专用任务改至 09:41。
原 youdaonote.py 改为 python3 scripts/youdao.py --sign-only，保留 09:50。
原密码登录需要完成官方验证。使用本人正常登录所得 Cookie 执行签到。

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
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import base64
import configparser
from contextlib import contextmanager
import fcntl
import fnmatch
import hashlib
import hmac
import http.cookiejar
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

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

TITLE = "有道云笔记每日空间奖励"
DISABLED = {"0", "false", "no", "off"}
BASE = "https://note.youdao.com"
LIMIT = 1024 * 1024
SIGN = "/yws/mapi/user?method=checkin"
BEIJING = timezone(timedelta(hours=8))


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def enabled(name, default="0"):
    return os.getenv(name, default).strip().lower() not in DISABLED | {""}


class TaskError(Exception):
    pass


class RestrictedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 登录跳转不代表业务成功，禁止重定向携带凭据。
        raise TaskError("接口发生重定向，可能需要重新登录")


def parse_cookie(line, *, migrated=False, sign_only=False):
    result = {}
    for part in line.split(";"):
        if not part.strip():
            continue
        name, sep, value = part.strip().partition("=")
        if (not sep or not name or not value
                or any(c in name for c in " \t\r\n:")
                or any(ord(c) < 32 or ord(c) == 127 or ord(c) > 255 for c in value)
                or (name in result and result[name] != value)):
            raise TaskError("Cookie 格式错误，请复制完整请求头")
        result[name] = value
    signed_session = sign_only and result.get("YNOTE_LOGIN") and result.get("YNOTE_SESS")
    if not result or (not migrated and not result.get("YNOTE_PERS") and not signed_session):
        raise TaskError("Cookie 缺少 YNOTE_PERS，请重新获取登录凭据")
    return result


class Client:
    def __init__(self, cookies, *, migrated=False, timeout=15):
        self.migrated = migrated
        self.timeout = timeout
        jar = http.cookiejar.CookieJar()
        for name, value in cookies.items():
            jar.set_cookie(http.cookiejar.Cookie(
                0, name, value, None, False, "note.youdao.com", False, False,
                "/", True, True, None, True, None, None, {}, False))
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar), RestrictedRedirect())

    def request(self, path, method="POST", require_json=True, detailed=False):
        agent = "YNote" if self.migrated else "Youdao-Qinglong/1.0"
        req = urllib.request.Request(
            BASE + path, data=b"" if method == "POST" else None,
            method=method, headers={"Accept": "application/json", "User-Agent": agent})
        try:
            with self.opener.open(req, timeout=self.timeout) as response:
                data = response.read(LIMIT + 1)
                if response.status != 200:
                    raise TaskError("接口 HTTP 状态异常")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 429):
                raise TaskError("登录凭据失效、需要验证或受到限流，请从官方入口处理") from None
            raise TaskError(f"接口 HTTP 错误 {exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TaskError("网络连接失败或超时") from None
        if len(data) > LIMIT:
            raise TaskError("接口响应超过大小限制")
        if not require_json:
            # 会话接口响应格式未在源码中声明；后续奖励接口必须逐项验证。
            return None
        try:
            result = json.loads(data)
        except (ValueError, UnicodeError):
            raise TaskError("接口未返回有效 JSON，可能需要重新登录") from None
        if not isinstance(result, dict):
            raise TaskError("接口响应结构异常")
        message = next((result[key] for key in ("message", "msg", "error") if isinstance(result.get(key), str)), "")
        if re.search(r"验证码|风控|限流|人机验证|captcha|verification required|rate.?limit", message, re.I):
            raise TaskError("服务端要求验证或限制请求频率，停止后续请求")
        if "errorCode" in result or ("error" in result and (not self.migrated or result["error"] not in (None, False, ""))):
            raise TaskError("接口返回业务错误，请检查登录状态")
        # 不臆测未知业务码含义；遇到未有依据的状态字段时失败闭合。
        use_old_success_code = self.migrated and type(result.get("code")) in (int, str) and str(result["code"]) == "0"
        if ("code" in result and not use_old_success_code) or (
            "success" in result and (not detailed or result["success"] is not True)
        ):
            raise TaskError("接口新增状态字段，需核对业务协议后继续")
        return result


def reward(result, key, *, migrated=False):
    value = result.get(key)
    if migrated and isinstance(value, str) and re.fullmatch(r"[0-9]{1,18}", value):
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TaskError("奖励字段缺失或无效，无法确认业务成功")
    return value // 1048576


def sign_reward(result, *, detailed=False, migrated=False):
    if not detailed:
        return reward(result, "space", migrated=migrated), ""
    try:
        if any(type(result.get(key)) not in (int, float, str) for key in ("space", "total", "time")):
            raise ValueError
        amount, total, stamp = (float(result[key]) for key in ("space", "total", "time"))
        if not all(math.isfinite(value) for value in (amount, total, stamp)) or not 0 <= amount <= total or stamp <= 0:
            raise ValueError
        signed_at = datetime.fromtimestamp(stamp / 1000).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError, OSError):
        raise TaskError("签到回执奖励或时间字段无效") from None
    return amount // 1048576, f"签到时间 {signed_at}；本次获得 {amount / 1048576:.1f} MB；累计获得 {total / 1048576:.1f} MB"


def account_ledger_key(cookies):
    for name in ("YNOTE_PERS", "YNOTE_LOGIN"):
        value = cookies.get(name)
        if value:
            return hashlib.sha256(f"{name}={value}".encode()).hexdigest()
    safe_key = json.dumps(sorted(cookies.items()), ensure_ascii=False)
    return hashlib.sha256(safe_key.encode()).hexdigest()


def ledger_record(location, day, records):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=location.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({"day": day, "accounts": records}, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(location)
    except OSError:
        raise TaskError("无法保存今日签到记录，停止重复提交风险") from None
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


@contextmanager
def protected_sign(cookies):
    location = Path(os.getenv("YOUDAO_STATE_FILE", "").strip() or Path(__file__).with_name(".youdao_sign_state.json"))
    location = location.expanduser().absolute()
    key = account_ledger_key(cookies)
    lock = location.with_name(location.name + ".lock")
    try:
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR, 0o600), "r+b") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            day = datetime.now(BEIJING).date().isoformat()
            state = json.loads(location.read_text()) if location.is_file() else {}
            if not isinstance(state, dict):
                raise ValueError
            records = state.get("accounts", {}) if state.get("day") == day else {}
            if not isinstance(records, dict):
                raise ValueError
            if records.get(key) == "pending":
                raise TaskError("本账号今日签到已提交且尚未确认，请在官方页面检查")
            if records.get(key) == "confirmed":
                yield False
                return
            records[key] = "pending"
            ledger_record(location, day, records)
            yield True
            records[key] = "confirmed"
            ledger_record(location, day, records)
    except (OSError, ValueError, RecursionError):
        raise TaskError("今日签到记录不可用，停止提交") from None


def identity(result, cookies):
    # 只显示官方返回的非敏感身份，不从会话 Cookie 推导身份。
    for key in ("nickname", "username", "displayName", "publicUid"):
        value = result.get(key)
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value)
            if value and not any(c in value for c in "\r\n") and not any(
                len(secret) >= 4 and secret in value for secret in cookies.values()
            ):
                # 手机号即使被标记为用户名也不输出。
                digits = "".join(c for c in value if c.isdigit())
                if key != "publicUid" and len(digits) >= 11:
                    continue
                log(f"官方账号身份（{key}）：{value}")


def notify(body, dry, sign_only=False):
    if not enabled("QINGLONG_NOTIFY", "1"):
        return "已关闭"
    selected = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    names = ("4cc5f70c13c67bbd", "youdao", "youdao.py", "scripts/youdao.py", "candidate.py")
    if sign_only:
        names += ("575d117646dd4fd8", "youdaonote.py", "scripts/youdaonote.py")
    if os.getenv("QINGLONG_NOTIFY", "auto").lower() == "auto" and selected is not None and not any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selected) if pattern for name in names
    ):
        return "已关闭"
    if dry:
        log("⏭️ 断网预演：模拟发送脱敏通知")
        return "预演模拟"
    paths = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR")
    if custom:
        paths.append(Path(custom))
    paths.extend([Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")])
    try:
        spec = importlib.util.find_spec("notify")
    except (ImportError, ValueError):
        spec = None
    candidates = ([Path(spec.origin)] if spec and spec.origin else [])
    candidates.extend(p / "notify.py" for p in paths)
    protected = {"YOUDAO_COOKIE", "DAILY_ACCOUNTS", "DAILY_OPTIONS", "YOUDAO_ACCOUNTS", "YOUDAO_CONFIG", "YOUDAO_DINGTALK"}
    child_env = {key: value for key, value in os.environ.items() if key not in protected}
    # 子进程设超时，禁止通知实现改变业务退出码或向日志输出凭据。
    for path in dict.fromkeys(candidates):
        if not path.is_file():
            continue
        program = ("import importlib.util,sys; "
                   "s=importlib.util.spec_from_file_location('ql_notify',sys.argv[1]); "
                   "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
                   "m.send(sys.argv[2],sys.argv[3])")
        try:
            subprocess.run([sys.executable, "-c", program, str(path), TITLE, body],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=20, check=True, env=child_env)
            return "已发送"
        except (OSError, subprocess.SubprocessError):
            log("⚠️ Python 通知发送失败，继续尝试兼容通知")
    for directory in paths:
        path = directory / "sendNotify.js"
        if not path.is_file():
            continue
        program = "Promise.resolve(require(process.argv[1]).sendNotify(process.argv[2],process.argv[3])).catch(()=>process.exit(1))"
        try:
            subprocess.run(["node", "-e", program, str(path), TITLE, body],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=20, check=True, env=child_env)
            return "已发送"
        except (OSError, subprocess.SubprocessError):
            log("⚠️ JavaScript 通知发送失败")
    log("⚠️ 通知不可用，保留业务退出码")
    return "不可用或失败"


def legacy_settings():
    config = configparser.ConfigParser(interpolation=None)
    config.read_dict({"account": {"cookie": "", "username": "", "password": ""},
                      "dingtalk": {"access_token": "", "secret": ""}, "schedule": {"time": "08:00"}})
    path = os.getenv("YOUDAO_CONFIG", "").strip()
    if path:
        try:
            with open(path, encoding="utf-8") as stream:
                config.read_file(stream)
        except (OSError, UnicodeError, configparser.Error):
            raise TaskError("无法读取旧有道 INI 配置") from None
    cookie = config["account"]["cookie"]
    old_account = bool(os.getenv("YOUDAO_ACCOUNTS") or config["account"]["username"] or config["account"]["password"])
    daily_time = os.getenv("YOUDAO_SCHEDULE_TIME", config["schedule"]["time"])
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", daily_time):
        raise TaskError("旧定时变量 YOUDAO_SCHEDULE_TIME 需要 HH:MM")
    bot = os.getenv("YOUDAO_DINGTALK")
    if bot is not None:
        token, sep, key = bot.partition("|")
        if bot and (not sep or not token or not key):
            raise TaskError("YOUDAO_DINGTALK 需要配套令牌和加签密钥")
    else:
        token = config["dingtalk"]["access_token"]
        key = config["dingtalk"]["secret"]
    if bool(token) != bool(key):
        raise TaskError("钉钉通知需要配套令牌和加签密钥")
    return cookie, old_account, daily_time, (token, key)


def dingtalk_notify(body, delivery, dry, bot, timeout):
    if dry or not all(bot) or delivery in {"已关闭", "预演模拟"}:
        return delivery
    token, key = bot
    timestamp = str(round(time.time() * 1000))
    signature = base64.b64encode(hmac.new(
        key.encode(), f"{timestamp}\n{key}".encode(), hashlib.sha256,
    ).digest()).decode()
    query = urlencode({"access_token": token, "timestamp": timestamp, "sign": signature})
    req = urllib.request.Request(
        "https://oapi.dingtalk.com/robot/send?" + query,
        data=json.dumps({"msgtype": "text", "text": {"content": TITLE + "\n" + body}}, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        opener = urllib.request.build_opener(RestrictedRedirect())
        with opener.open(req, timeout=timeout) as response:
            outcome = json.loads(response.read(65536))
        if response.status == 200 and isinstance(outcome, dict) and outcome.get("errcode") == 0:
            return "已发送"
    except (OSError, ValueError, TaskError):
        pass
    log("⚠️ 钉钉投递结果未确认")
    return delivery


def migrated_account(raw):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise TaskError("DAILY_OPTIONS 必须是对象")
    settings = options.get("YOUDAO")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise TaskError("YOUDAO 选项不得包含凭据")
    original = json.loads(raw) if raw.startswith("{") else {"cookie": raw}
    if not isinstance(original, dict):
        raise TaskError("YOUDAO 凭据必须是对象")
    config = {**settings, **original}
    if config.get("proxy") not in (None, False, ""):
        raise TaskError("YOUDAO 账号行不支持代理")
    cookie = config.get("cookie")
    if not isinstance(cookie, str) or not cookie.strip():
        raise TaskError("YOUDAO 账号行缺少 Cookie")
    ad_count = config.get("ad_count", 0)
    if ad_count is None:
        ad_count = 0
    if type(ad_count) not in (int, float, str, bool):
        raise TaskError("广告次数必须是数值")
    try:
        ad_count = math.floor(float(ad_count))
    except (ValueError, OverflowError):
        ad_count = 0
    return parse_cookie(cookie.strip(), migrated=True), max(0, min(ad_count, 3))


def load_accounts(dedicated_count, legacy_cookie="", sign_only=False):
    dedicated = [(line.strip(), False) for line in os.getenv("YOUDAO_COOKIE", "").splitlines() if line.strip()]
    if not dedicated and legacy_cookie:
        dedicated.append((legacy_cookie.strip(), False))
    migrated = []
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        tag, delimiter, raw = line.strip().partition("|")
        if delimiter and tag.strip().upper() == "YOUDAO":
            migrated.append((raw.strip(), True))
    accounts = []
    seen = set()
    for raw, old in dedicated + migrated:
        try:
            cookies, ad_count = migrated_account(raw) if old else (parse_cookie(raw, sign_only=sign_only), dedicated_count)
        except (TaskError, ValueError, RecursionError):
            accounts.append((None, 0, old))
            continue
        key = account_ledger_key(cookies)
        if key not in seen:
            seen.add(key)
            accounts.append((cookies, ad_count, old))
    return accounts


def run(sign_only=False):
    started = time.monotonic()
    global_dry = enabled("YOUDAO_DRY_RUN")
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    legacy_cookie, old_account, bot, options_error = "", False, ("", ""), ""
    timeout = 15
    try:
        if sign_only:
            legacy_cookie, old_account, _, bot = legacy_settings()
        if os.getenv("YOUDAO_TIMEOUT", "") or sign_only:
            timeout = float(os.getenv("YOUDAO_TIMEOUT", "20" if sign_only else "15"))
            if not 1 <= timeout <= 120:
                raise ValueError
    except ValueError:
        options_error = "YOUDAO_TIMEOUT 须为 1 至 120 秒"
    except TaskError as error:
        options_error = str(error)
    accounts = [] if options_error else load_accounts(3 if enabled("YOUDAO_AD_REWARDS", "1") else 0, legacy_cookie, sign_only)
    dry = global_dry or (daily_dry and bool(accounts) and all(old for _, _, old in accounts))
    title = "有道云笔记签到" if sign_only else TITLE
    log(f"🎯 {title}")
    log(f"开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{'断网预演' if dry else '实际运行'}；账号数：{len(accounts)}")
    totals = {"success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
    results = []
    config_error = not accounts
    if config_error:
        options_error = options_error or (
            "旧密码登录需要完成官方验证；请正常登录，将本人 Cookie 配置为 YOUDAO_COOKIE"
            if old_account else "请设置 YOUDAO_COOKIE，或沿用 DAILY_ACCOUNTS 的 YOUDAO 行"
        )
        log("❌ 配置错误：" + options_error)
    for index, (cookies, ad_count, old) in enumerate(accounts, 1):
        account_dry = global_dry or (old and daily_dry)
        account_start = time.monotonic()
        counts = {key: 0 for key in totals}
        earned = 0
        if sign_only:
            stages = [("每日签到", SIGN, "space", True)]
        else:
            stages = [("同步奖励", "/yws/api/daupromotion?method=sync", "rewardSpace", True),
                      ("每日签到", SIGN, "space", True)]
            stages.extend((f"广告奖励 {n}/3", "/yws/mapi/user?method=adRandomPrompt", "space", n <= ad_count)
                          for n in range(1, 4))
        planned = len(stages) + 1
        log(f"╭─ 👤 账号 {index}/{len(accounts)}")
        completed = 0
        stage_start = account_start
        try:
            if cookies is None:
                raise TaskError("Cookie 或账号选项配置无效")
            client = None if account_dry else Client(cookies, migrated=old or sign_only, timeout=timeout)
            stage_start = time.monotonic()
            log(f"▶️ 账号 {index} 阶段 1/{planned}：刷新登录会话")
            if client:
                client.request("/login/acc/pe/getsess?product=YNOTE", "GET", False)
            counts["success"] += 1
            completed += 1
            log(f"{'⏭️ 预演：不发送请求' if account_dry else '✅ 会话请求完成，等待奖励接口验证登录'}；"
                f"耗时 {time.monotonic() - stage_start:.2f} 秒；进度 1/{planned} ({100 // planned}%)")
            for number, (label, path, key, selected) in enumerate(stages, 2):
                stage_start = time.monotonic()
                log(f"▶️ 账号 {index} 阶段 {number}/{planned}：{label}")
                if not selected:
                    counts["skipped"] += 1
                    completed += 1
                    log(f"⏭️ 此账号未选择该广告奖励；耗时 {time.monotonic() - stage_start:.2f} 秒；"
                        f"进度 {completed}/{planned} ({completed * 100 // planned}%)")
                    continue
                if account_dry:
                    log("⏭️ 预演：接口、方法和奖励校验已就绪，不发送请求")
                else:
                    if old and number > 4:
                        time.sleep(0.5)
                    detail = ""
                    if path == SIGN:
                        with protected_sign(cookies) as send:
                            if not send:
                                counts["alreadyComplete"] += 1
                                completed += 1
                                log(f"☑️ 今日已核验签到；耗时 {time.monotonic() - stage_start:.2f} 秒；"
                                    f"进度 {completed}/{planned} ({completed * 100 // planned}%)")
                                continue
                            result = client.request(path, detailed=sign_only)
                            space, detail = sign_reward(result, detailed=sign_only, migrated=old)
                    else:
                        result = client.request(path)
                        space = reward(result, key, migrated=old)
                    identity(result, cookies)
                    earned += space
                    log(f"✅ {label}已确认，{detail or f'空间奖励 {space}M'}")
                counts["success"] += 1
                completed += 1
                log(f"阶段耗时 {time.monotonic() - stage_start:.2f} 秒；进度 {completed}/{planned} ({completed * 100 // planned}%)")
        except TaskError as exc:
            counts["failed"] += 1
            counts["skipped"] = planned - completed - 1
            log(f"❌ 账号 {index}：{exc}；阶段耗时 {time.monotonic()-stage_start:.2f} 秒；后续步骤已跳过")
        except Exception:
            counts["failed"] += 1
            counts["skipped"] = planned - completed - 1
            log(f"❌ 账号 {index}：未预期的本地错误，已隐藏异常详情；阶段耗时 {time.monotonic()-stage_start:.2f} 秒")
        for key in totals:
            totals[key] += counts[key]
        ok = counts["failed"] == 0
        results.append({"account": index, "ok": ok, "statistics": counts})
        log(f"╰─ 账号 {index} 统计：总任务 {planned}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failed']}；耗时 {time.monotonic() - account_start:.2f} 秒")
        log(f"获取空间: {'预演未领取' if account_dry else '+' + str(earned) + 'M（仅已确认奖励）'}")
    succeeded = sum(item["ok"] for item in results)
    failed = len(results) - succeeded
    exit_code = 1 if config_error or failed else 0
    status = "configuration-error" if config_error else ("partial-failure" if failed and succeeded else "failure" if failed else "dry-run" if dry else "success")
    body = f"状态：{status}；账号总数：{len(accounts)}；成功：{succeeded}；失败：{failed}；预演：{'是，未验证真实业务' if dry else '否'}"
    summary_rows = [body, *(f"{label} {totals[key]}" for key, label in (
        ("success", "✅ 成功"), ("alreadyComplete", "☑️ 已完成"), ("skipped", "⏭️ 跳过"), ("failed", "❌ 失败"),
    ))]
    summary_rows.extend(f"账号 {item['account']} · {'成功' if item['ok'] else '失败'}" for item in results)
    if options_error:
        summary_rows.append(options_error)
    footer, _ = random_text(dry_run=dry or config_error, timeout=3.0)
    notification_text = "\n".join([*summary_rows, footer])
    notification = notify(notification_text, dry, sign_only)
    if sign_only:
        notification = dingtalk_notify(notification_text, notification, dry, bot, timeout)
    log("----------------------------------------")
    for row in summary_rows:
        log(row)
    log(f"子任务统计：{json.dumps(totals, ensure_ascii=False)}；总耗时 {time.monotonic()-started:.2f} 秒")
    log(f"完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}；通知：{notification}；最终状态：{status}")
    print("TASK_SUMMARY=" + json.dumps({"task": title, "mode": "dry-run" if dry else "live", "status": status,
          "accounts": len(accounts), "succeeded": succeeded, "failed": failed, "statistics": totals,
          "notification": notification, "results": results, "exitCode": exit_code}, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--sign-only", action="store_true", help="运行原 09:50 签到任务")
    parser.add_argument("--daemon", action="store_true", help="沿用旧签到常驻定时")
    args = parser.parse_args()
    if not args.daemon or enabled("YOUDAO_DRY_RUN"):
        return run(args.sign_only or args.daemon)
    while True:
        try:
            _, _, daily_time, _ = legacy_settings()
        except TaskError:
            return run(True)
        now = datetime.now()
        hour, minute = map(int, daily_time.split(":"))
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        time.sleep((target - now).total_seconds())
        run(True)


if __name__ == "__main__":
    sys.exit(main())
