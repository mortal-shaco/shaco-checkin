#!/usr/bin/env python3
# name: 鸿星尔克签到与积分查询
# cron: 48 9 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 核验账号配置,查询积分明细,提交会员签到

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from hashlib import md5
import inspect
import io
import json
import math
import os
from pathlib import Path
import re
from secrets import randbelow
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

TITLE = "鸿星尔克签到与积分查询"
BASE_URL = "https://hope.demogic.com/gic-wx-app"
APP_ID = "wxa1f1fa3785a47c7d"
ACCOUNT_FIELDS = {
    "member_id": "memberId", "enterprise_id": "enterpriseId", "unionid": "unionid",
    "openid": "openid", "wx_openid": "wxOpenid",
}
DEFAULT_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781 "
    "NetType/WIFI MiniProgramEnv/Windows WindowsWechat/4.0"
)
STEPS = ("核验账号配置", "查询积分明细", "提交会员签到")
STATES = {"success": "✅ 成功", "already_complete": "☑️ 已完成", "skipped": "⏭️ 跳过", "failed": "❌ 失败"}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
SELECTORS = ("8f2a9a5ae3fed5d4", "2eeae7b152108dae", "erke.py", "scripts/erke.py",
             "comeonbabyy1_qiandao_jiaob_erke.py", "scripts/comeonbabyy1_qiandao_jiaob_erke.py")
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
    try:
        data = json.loads(row)
    except (ValueError, RecursionError):
        raise TaskError("每个账号须为单行 JSON 对象") from None
    if not isinstance(data, dict):
        raise TaskError("每个账号须为单行 JSON 对象")
    values = {name: data.get(name) for name in ACCOUNT_FIELDS}
    values["user_agent"] = data.get("user_agent", DEFAULT_AGENT)
    for name, value in values.items():
        if not isinstance(value, str) or not value.strip() or re.search(r"[\x00-\x1f\x7f]", value):
            raise TaskError(f"字段 {name} 缺失或格式无效")
    try:
        values["enterprise_id"].encode("latin-1")
        values["user_agent"].encode("latin-1")
    except UnicodeEncodeError:
        raise TaskError("企业编号或 User-Agent 不是有效的请求头值") from None
    return values


def request_for(account, signing):
    timestamp = now().strftime("%Y-%m-%d %H:%M:%S")
    transaction = APP_ID + timestamp
    nonce = randbelow(10_000_000)
    signature = md5(
        f"timestamp={timestamp}transId={transaction}secret=damogic8888random={nonce}memberId={account['member_id']}".encode()
    ).hexdigest()
    form = {api: account[key] for key, api in ACCOUNT_FIELDS.items()}
    form.update(
        cliqueId="-1", cliqueMemberId="-1", useClique=0 if signing else "0",
        random=nonce, appid=APP_ID, transId=transaction, sign=signature, timestamp=timestamp,
        gicWxaVersion="3.9.56",
        launchOptions=json.dumps({"path": "pages/authorize/authorize", "query": {}, "scene": 1101,
                                  "referrerInfo": {}, "apiCategory": "default"}, separators=(",", ":")),
    )
    if signing:
        form["source"] = "wxapp"
        path, body, content_type = "/sign/member_sign.json", json.dumps(form), "application/json;charset=UTF-8"
    else:
        form.update(currentPage=1, pageSize=5)
        path, body, content_type = "/integral_record.json", parse.urlencode(form), "application/x-www-form-urlencoded"
    return request.Request(BASE_URL + path, method="POST", data=body.encode(), headers={
        "Content-Type": content_type, "User-Agent": account["user_agent"], "sign": account["enterprise_id"],
        "channelEntrance": "wx_app", "xweb_xhr": "1", "Pragma": "no-cache", "Cache-Control": "no-cache",
        "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty",
        "Referer": f"https://servicewechat.com/{APP_ID}/85/page-frame.html", "Accept-Language": "zh-CN,zh;q=0.9",
    })


def receive(opener, req):
    try:
        with opener.open(req, timeout=30) as response:
            if response.getcode() != 200:
                raise TaskError("HTTP 状态未确认成功")
            raw = response.read(1_048_577)
    except error.HTTPError as exc:
        status = exc.code
        if exc.fp is not None:
            exc.close()
        raise TaskError(f"官方接口返回 HTTP {status}") from None
    except (OSError, ValueError):
        raise TaskError("网络请求未取得回执") from None
    if len(raw) > 1_048_576:
        raise TaskError("接口回执超过大小限制")
    try:
        response = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("官方回执不是有效 JSON") from None
    if not isinstance(response, dict):
        raise TaskError("官方回执结构异常")
    return response


def points_receipt(response):
    detail = response.get("response")
    if not isinstance(detail, dict):
        raise TaskError("积分回执缺少数据")
    total = detail.get("accumulatPoints")
    frozen = detail.get("frozenPoints")
    if not all(type(value) in (int, float) and math.isfinite(value) for value in (total, frozen)):
        raise TaskError("累计积分或冻结积分无效")
    message = f"累计积分 {total:g}，冻结积分 {frozen:g}，可用积分 {total - frozen:g}"
    page = detail.get("page")
    count = page.get("totalCount") if isinstance(page, dict) else None
    if type(count) is int and count >= 0:
        message += f"，积分记录数 {count}"
    return message


def read_receipt(response, signing):
    code = str(response.get("code", "")).strip()
    message = response.get("message") or response.get("msg") or ""
    if response.get("success") is False or response.get("error"):
        raise TaskError("业务接口明确返回失败")
    if signing and code == "1001":
        if not message or (isinstance(message, str) and "已签到" in message and not re.search("未|失败|不能", message)):
            return "already_complete", "官方确认今日已签到"
        raise TaskError("签到回执未明确确认已签到")
    if code not in {"0000", "0", "200"}:
        raise TaskError("官方业务码未确认成功")
    if signing:
        return "success", "官方确认会员签到成功"
    return "success", points_receipt(response)


def public_identity(response, account):
    detail = response.get("response")
    for item in (response, detail):
        if not isinstance(item, dict):
            continue
        for name in ("nickname", "nickName", "username", "displayName", "publicUid"):
            value = item.get(name)
            if type(value) not in (str, int):
                continue
            text = str(value)
            if (0 < len(text) <= 80 and not re.search(r"[\x00-\x1f\x7f]|(?<!\d)1[3-9]\d{9}(?!\d)|\S+@\S+", text)
                    and not any(account[key] in text for key in ACCOUNT_FIELDS)):
                return text
    return ""


def run_account(index, size, row, dry, used, opener):
    start = time.monotonic()
    outcome = {}
    account = None
    duplicate = False
    log(f"==== 账号 {index}/{size} 开始 ====")
    for number, name in enumerate(STEPS, 1):
        phase_started = time.monotonic()
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {name} · 开始")
        try:
            if number == 1:
                account = parse_account(row)
                identity = account["enterprise_id"], account["member_id"]
                duplicate = identity in used
                used.add(identity)
                flag, detail = "success", "字段格式验证通过"
            elif account is None:
                flag, detail = "skipped", "账号配置校验失败"
            elif duplicate:
                flag, detail = "skipped", "同企业的会员已纳入本轮"
            elif dry:
                request_for(account, signing=number == 3)
                flag, detail = "skipped", "请求参数可构造，断网预演未发送"
            else:
                signing = number == 3
                response = receive(opener, request_for(account, signing))
                flag, detail = read_receipt(response, signing)
                if official_name := public_identity(response, account):
                    detail = f"官方账号 {official_name} · {detail}"
        except TaskError as exc:
            flag, detail = "failed", str(exc)
        except (ValueError, OverflowError):
            flag, detail = "failed", "账号参数或回执字段超出支持范围"
        step = STEPS[number - 1]
        outcome[step] = (flag, detail)
        log(f"账号 {index} · 阶段 {number}/{len(STEPS)} {step} · {STATES[flag]} · {detail} · "
            f"耗时 {time.monotonic() - phase_started:.2f} 秒")
        log(f"📊 账号 {index} · 进度 {number}/{len(STEPS)} ({100 * number / len(STEPS):.1f}%)")
    elapsed = time.monotonic() - start
    counts = count_outcomes(outcome.values())
    for line in counts_lines(f"账号 {index} 结果", counts):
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
    spec = importlib.util.spec_from_file_location("ql_erke_notify", file)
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
    child_env = {k: v for k, v in env.items() if not k.startswith("ERKE_")}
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
    raw = env.get("ERKE_DRY_RUN", "0").strip().lower()
    dry = raw in ENABLED
    rows = [row for row in env.get("ERKE_ACCOUNTS", "").splitlines() if row.strip()]
    log("=" * 58)
    log(f"📋 {TITLE} · 开始时间 {now():%Y-%m-%d %H:%M:%S} · {'断网预演' if dry else '正式执行'} · 账号数 {len(rows)}")
    config_error = None
    if raw not in ENABLED | DISABLED:
        config_error = "ERKE_DRY_RUN 须为布尔开关"
    elif not rows:
        config_error = "请填写 ERKE_ACCOUNTS，每个非空行一个账号"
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
