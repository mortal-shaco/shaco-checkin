#!/usr/bin/env python3
# name: 华润通微信签到
# cron: 54 9 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 核验账号配置,构造并提交加密签到,核验签到业务回执

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import base64
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from hashlib import md5
import hmac
import inspect
import io
import json
import os
from pathlib import Path
import re
from secrets import token_bytes
import subprocess
import sys
import time
from urllib import error, parse, request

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

TITLE = "华润通微信签到"
SIGN_URL = "https://mid.huaruntong.cn/api/points/saveQuestionSignin"
APP_ID = "API_AUTH_WEB"
PUBLIC_SIGNING_ID = b"c274fc67-19f9-47ba-bb84-585a2e3a1f6a"
ENCRYPTION_KEY = """-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDuAiqDmvn9Rf15o21qkDxN0rUf
ZsX6rVBrtfgY6tamN2Yn+1D3eHZJuKNlucyqeBr6nmfN2srYAX+oyCXr5vWwFclj
PuWh8aSASqyk7MfbAv5Q4VqYS7lsYUQRdw4plZG0NASDeBvHWi3lsHjGfNb7iUvg
rk312EDfBHtRgDvB0QIDAQAB
-----END PUBLIC KEY-----"""
DEFAULT_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1"
BODY_FIELDS = {
    "channelId": "APP", "merchantCode": "1641000001532", "storeCode": "qiandaosonjifen",
    "sysId": "T0000001", "transactionUuid": "", "inviteCode": "",
}
ACCOUNT_SCOPE = ("token", "channelId", "merchantCode", "storeCode", "sysId")
STEPS = ("核验账号配置", "构造并提交加密签到", "核验签到业务回执")
STATES = {"success": "✅ 成功", "already_complete": "☑️ 已完成", "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
SELECTORS = ("8d1f195e1b3e02a0", "13902b7b1dd570d1", "huaruntong_wx.py", "scripts/huaruntong_wx.py",
             "comeonbabyy1_qiandao_jiaob_huaruntong_wx.py", "scripts/comeonbabyy1_qiandao_jiaob_huaruntong_wx.py")
BEIJING = timezone(timedelta(hours=8))


class TaskError(Exception):
    pass


class FixedOrigin(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def now():
    return datetime.now(BEIJING)


def log(message):
    print(f"[{now():%H:%M:%S}] {message}", flush=True)


def parse_account(row):
    if row.startswith("{"):
        try:
            data = json.loads(row)
        except (ValueError, RecursionError):
            raise TaskError("每个账号须为单行 JSON 对象或 token") from None
        if not isinstance(data, dict):
            raise TaskError("账号须为 JSON 对象")
    else:
        data = {"token": row}
    token = data.get("token")
    if not isinstance(token, str) or not token or re.search(r"[\s\x00-\x1f\x7f]", token):
        raise TaskError("token 缺失或含有空白字符")
    answer = data.get("answerResult", 1)
    if type(answer) is not int:
        raise TaskError("answerResult 须为整数")
    payload = {name: data.get(name, value) for name, value in BODY_FIELDS.items()}
    for name, value in payload.items():
        if not isinstance(value, str) or re.search(r"[\x00-\x1f\x7f]", value):
            raise TaskError(f"账号字段 {name} 无效")
    agent = data.get("user_agent") or DEFAULT_AGENT
    if not isinstance(agent, str) or not re.fullmatch(r"[\x20-\x7e\xa0-\xff]+", agent):
        raise TaskError("User-Agent 格式无效")
    return {**payload, "answerResult": answer, "token": token}, agent


def request_for(account, user_agent):
    try:
        from Crypto.Cipher import AES, PKCS1_OAEP
        from Crypto.PublicKey import RSA
        from Crypto.Util.Padding import pad
    except ImportError:
        raise TaskError("缺少青龙依赖 pycryptodome") from None
    payload = {
        **account, "apiPath": parse.quote(parse.urlsplit(SIGN_URL).path, safe=""),
        "appId": APP_ID, "timestamp": time.time_ns() // 1_000_000,
    }
    signed_fields = "&".join(f"{name}={payload[name]}" for name in sorted(payload))
    payload["signature"] = hmac.new(PUBLIC_SIGNING_ID, signed_fields.encode(), md5).hexdigest()
    key = token_bytes(16)
    data = AES.new(key, AES.MODE_CBC, bytes(16)).encrypt(
        pad(json.dumps(payload, separators=(",", ":")).encode(), AES.block_size)
    )
    envelope = {
        "key": base64.b64encode(PKCS1_OAEP.new(RSA.import_key(ENCRYPTION_KEY)).encrypt(key)).decode("ascii"),
        "data": base64.b64encode(data).decode("ascii"),
    }
    return request.Request(SIGN_URL, method="POST", data=json.dumps(envelope).encode(), headers={
        "User-Agent": user_agent,
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "X-HRT-MID-NEWRISK": "newRisk",
        "X-Hrt-Mid-Appid": APP_ID,
        "Origin": "https://cloud.huaruntong.cn",
        "Referer": "https://cloud.huaruntong.cn/",
    })


def receive(opener, req):
    try:
        with opener.open(req, timeout=20) as response:
            if response.getcode() != 200:
                raise TaskError("HTTP 状态未确认成功")
            raw = response.read(262_145)
    except error.HTTPError as exc:
        status = exc.code
        if exc.fp is not None:
            exc.close()
        raise TaskError(f"官方接口返回 HTTP {status}") from None
    except (OSError, ValueError):
        raise TaskError("网络请求未取得回执") from None
    if len(raw) > 262_144:
        raise TaskError("接口回执超过大小限制")
    try:
        response = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("官方回执不是有效 JSON") from None
    if not isinstance(response, dict):
        raise TaskError("官方回执结构异常")
    return response


def confirm(response, account):
    if response.get("code") != "S0A00000" or response.get("success") is False or response.get("error"):
        raise TaskError("官方未明确确认签到成功，未自动重试")
    for item in (response.get("data"), response.get("result"), response):
        if not isinstance(item, dict):
            continue
        for name in ("nickname", "nickName", "userName", "username", "displayName", "publicUid"):
            value = item.get(name)
            if type(value) not in (str, int):
                continue
            text = str(value)
            if (0 < len(text) <= 80 and not re.search(r"[\x00-\x1f\x7f]|(?<!\d)1[3-9]\d{9}(?!\d)|\S+@\S+", text)
                    and not any(account[field] and account[field] in text for field in ("token", "transactionUuid", "inviteCode"))):
                return f"官方账号 {text} · 签到已确认"
    return "官方确认签到成功（S0A00000）"


def run_account(index, size, row, dry, used, opener):
    start = time.monotonic()
    account, response = None, None
    duplicate = False
    outcome = {}
    log(f"==== 账号 {index}/{size} 开始 ====")
    for number, step in enumerate(STEPS, 1):
        phase_started = time.monotonic()
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {step} · 开始")
        try:
            if number == 1:
                account, agent = parse_account(row)
                identity = tuple(account[name] for name in ACCOUNT_SCOPE)
                duplicate = identity in used
                used.add(identity)
                flag, detail = "success", "字段格式验证通过"
            elif account is None:
                flag, detail = "skipped", "账号配置校验失败"
            elif duplicate:
                flag, detail = "skipped", "同账号及活动已纳入本轮"
            elif number == 2:
                outgoing = request_for(account, agent)
                if dry:
                    flag, detail = "skipped", "加密请求已构造，断网预演未发送"
                else:
                    response = receive(opener, outgoing)
                    flag, detail = "success", "收到官方 JSON 回执"
            elif response is None:
                flag, detail = "skipped", "断网演练未发请求" if dry else "无可核验的官方回执"
            else:
                flag, detail = "success", confirm(response, account)
        except TaskError as exc:
            flag, detail = "failed", str(exc)
        except (ValueError, TypeError, OverflowError):
            flag, detail = "failed", "加密参数或回执格式异常"
        outcome[step] = flag, detail
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {step} · {STATES[flag]} · {detail} · "
            f"耗时 {time.monotonic() - phase_started:.2f} 秒")
        log(f"📊 账号 {index} · 进度 {number}/{len(STEPS)} ({100 * number / len(STEPS):.1f}%)")
    elapsed = time.monotonic() - start
    for line in counts_lines(f"账号 {index} 结果", count_outcomes(outcome.values())):
        log(line)
    log(f"==== 账号 {index} 结束 · 耗时 {elapsed:.2f} 秒 ====")
    return outcome, elapsed


def count_outcomes(outcomes):
    values = dict.fromkeys(STATES, 0)
    for flag, _ in outcomes:
        values[flag] += 1
    return values


def counts_lines(title, counts):
    return [f"📊 {title} · 总数 {sum(counts.values())}",
            *(f"{STATES[flag]} {counts[flag]}" for flag in STATES)]


NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_hrt_wx_notify", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    send = module.send
else:
    try:
        from notify import send
    except ImportError:
        raise SystemExit(3)
raise SystemExit(1 if send(title, sys.stdin.read()) is False else 0)
'''


def notify(env, body, dry):
    mode = str(env.get("QINGLONG_NOTIFY", "auto")).strip().lower()
    if mode not in ENABLED | {"auto"}:
        return "未启用"
    if "QINGLONG_NOTIFY_SCRIPTS" in env:
        patterns = re.split(r"[,;\s]+", env["QINGLONG_NOTIFY_SCRIPTS"])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return "未选中"
    if dry:
        log(body.replace("\n", " | "))
        return "断网预演"
    panel = getattr(getattr(builtins, "QLAPI", None), "systemNotify", None)
    if callable(panel):
        try:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                sent = panel(TITLE, body)
                if inspect.isawaitable(sent):
                    sent = asyncio.run(sent)
            return "已发送" if sent is not False else "通知失败"
        except Exception:
            return "通知失败"
    paths = [Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory))
    candidates = [str(root / "notify.py") for root in paths if (root / "notify.py").is_file()] + [""]
    child_env = {k: v for k, v in env.items() if not k.startswith("HRT_WX_")}
    for script in candidates:
        try:
            run = subprocess.run([sys.executable, "-c", NOTIFY, script, TITLE], input=body, text=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
        if run.returncode != 3:
            return "已发送" if run.returncode == 0 else "通知失败"
    for folder in paths:
        script = folder / "sendNotify.js"
        if not script.is_file():
            continue
        js = """
const fs = require('node:fs');
const {sendNotify} = require(process.argv[1]);
Promise.resolve().then(() => sendNotify(process.argv[2], fs.readFileSync(0, 'utf8')))
  .then(result => { if (result === false) process.exitCode = 1; })
  .catch(() => { process.exitCode = 1; });
"""
        try:
            run = subprocess.run(["node", "-e", js, str(script), TITLE], input=body, text=True, env=child_env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            return "已发送" if run.returncode == 0 else "通知失败"
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
    return "通知组件不可用"


def main(env=None, opener=None):
    env = os.environ if env is None else env
    started = time.monotonic()
    raw = env.get("HRT_WX_DRY_RUN", "0").strip().lower()
    dry = raw in ENABLED
    rows = [row for row in env.get("HRT_WX_ACCOUNTS", "").splitlines() if row.strip()]
    log("=" * 58)
    log(f"📋 {TITLE} · 开始时间 {now():%Y-%m-%d %H:%M:%S} · {'断网预演' if dry else '正式执行'} · 账号数 {len(rows)}")
    config_error = None
    if raw not in ENABLED | DISABLED:
        config_error = "HRT_WX_DRY_RUN 须为布尔开关"
    elif not rows:
        config_error = "请填写 HRT_WX_ACCOUNTS，每个非空行一个账号"
    if config_error:
        log(f"❌ {config_error}")
    used = set()
    results = []
    if not config_error:
        opener = opener or request.build_opener(FixedOrigin(), request.ProxyHandler({}))
        for index, row in enumerate(rows, 1):
            results.append(run_account(index, len(rows), row, dry, used, opener))
    failures = sum(any(flag == "failed" for flag, _ in report.values()) for report, _ in results)
    signed = sum(report[STEPS[-1]][0] == "success" for report, _ in results)
    details = {step: count_outcomes(report[step] for report, _ in results) for step in STEPS}
    totals = count_outcomes(item for report, _ in results for item in report.values())
    status = ("configuration-error" if config_error else "partial-failure" if 0 < failures < len(results)
              else "failure" if failures else "dry-run" if dry else "success")
    exit_code = int(bool(config_error or failures))
    lines = [f"账号 {len(rows)} · 签到成功 {signed} · 执行失败 {failures} · 状态 {status}",
             *counts_lines("全任务统计", totals)]
    if config_error:
        lines.append(f"❌ {config_error}")
    for index, (report, elapsed) in enumerate(results, 1):
        lines.append(f"账号 {index} · 耗时 {elapsed:.2f} 秒")
        lines.extend(f"{step} · {STATES[flag]} · {message}" for step, (flag, message) in report.items())
    footer, _ = random_text(dry_run=dry or bool(config_error), timeout=3.0)
    delivery = notify(env, "\n".join([*lines, footer]), dry or bool(config_error))
    log("=" * 58)
    for line in lines:
        log(line)
    elapsed = time.monotonic() - started
    log(f"完成时间 {now():%Y-%m-%d %H:%M:%S} · 总耗时 {elapsed:.2f} 秒 · 通知 {delivery} · 最终状态 {status}")
    summary = {
        "task": TITLE, "status": status, "mode": "dry-run" if dry else "live", "accounts": len(rows),
        "success": signed, "failed": failures, "task_details": details,
        "steps": {**totals, "alreadyComplete": totals["already_complete"]},
        "notification": delivery, "elapsedSeconds": round(elapsed, 3), "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
