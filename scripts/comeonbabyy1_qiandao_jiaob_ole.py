#!/usr/bin/env python3
# name: Ole精品超市签到
# cron: 53 9 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 检查账号参数,每日签到
"""汇合 Ole 每日任务的两种账号输入，按同一门店和账号避免重复签到。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
import inspect
import io
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from urllib import error, request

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


TITLE = "Ole 精品超市签到"
FIELDS = {"session_id": "sessionId", "device_name": "Device-Name", "unique": "unique", "ole_wx_open_id": "oleWxOpenId"}
STEPS = ("检查账号参数", "每日签到")
URL = "https://ole-app.crvole.com.cn/vgdt_app_api/v1/vgdt-fea-app-member/front_api/member_sign"
DEFAULTS = {"shop_code": "205368", "city_id": "c_region_11122",
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/126.0.0.0 Safari/537.36 MicroMessenger/7.0.20.1781(0x6700143B) "
                          "NetType/WIFI MiniProgramEnv/Mac MacWechat/WMPF MacWechat/3.8.7(0x13080712) UnifiedPCMacWechat(0xf26405f0) XWEB/13910"}
SELECTORS = ("298cb5cdd1a60602", "89d9992e56504271", "ole.py", "scripts/ole.py",
             "comeonbabyy1_qiandao_jiaob_ole.py", "scripts/comeonbabyy1_qiandao_jiaob_ole.py")
ENABLED = {"1", "true", "yes", "on"}
STATUS = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
          "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}


class TaskError(RuntimeError):
    pass


class FixedOrigin(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(text):
    print(f"[{datetime.now():%H:%M:%S}] {text}", flush=True)


def account_rows(env):
    source = env.get("OLE_ACCOUNT_SOURCE", "all").strip().lower()
    if source not in {"all", "canonical", "legacy"}:
        raise TaskError("账号来源须为 all、canonical 或 legacy")
    rows = [line for line in env.get("OLE_ACCOUNTS", "").splitlines() if line.strip()] if source != "legacy" else []
    legacy = env.get("OLE_CONFIG_JSON", "")
    if source != "canonical" and legacy.strip():
        try:
            legacy_rows = json.loads(legacy)["huaruntong"]["ole"]["accounts"]
            if not isinstance(legacy_rows, list):
                raise ValueError()
            rows.extend(legacy_rows)
        except (TypeError, KeyError, ValueError, RecursionError):
            rows.append(TaskError("旧配置缺少 Ole 账号数组"))
    return rows


def parse_account(row):
    if isinstance(row, TaskError):
        raise row
    try:
        data = json.loads(row) if isinstance(row, str) else row
    except (ValueError, RecursionError):
        raise TaskError("账号须为单行 JSON 对象") from None
    if not isinstance(data, dict):
        raise TaskError("账号须为单行 JSON 对象")
    values = {**{k: data.get(k, v) for k, v in DEFAULTS.items()},
              **{k: data.get(k) for k in FIELDS}}
    for name, value in values.items():
        if not isinstance(value, str) or not value.strip() or not re.fullmatch(r"[\x20-\x7e\xa0-\xff]+", value):
            raise TaskError(f"字段 {name} 缺少有效的请求头值")
    return values


def checkin(opener, account):
    headers = {name: account[key] for key, name in FIELDS.items()}
    headers.update({"User-Agent": account["user_agent"], "Content-Type": "application/json", "Tenant-Channel": "OLE",
                    "cityId": account["city_id"], "shopCode": account["shop_code"], "Tenant": "VGDT", "channel": "wxmini",
                    "os": "ios", "appVersion": "1.10.17", "Accept-Language": "zh-CN,zh;q=0.9",
                    "Referer": "https://servicewechat.com/wx6c61aaeba1551439/93/page-frame.html"})
    data = json.dumps({"enter_shop_code": account["shop_code"]}).encode()
    req = request.Request(URL, headers=headers, data=data, method="POST")
    try:
        with opener.open(req, timeout=20) as res:
            if res.getcode() != 200:
                raise TaskError("HTTP 响应未确认签到")
            raw = res.read(262145)
    except error.HTTPError as exc:
        status = exc.code
        exc.close()
        raise TaskError(f"签到接口返回 HTTP {status}") from None
    except (OSError, ValueError):
        raise TaskError("网络请求未取得回执") from None
    if len(raw) > 262144:
        raise TaskError("响应超过限制")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("签到返回非 JSON 数据") from None
    if not isinstance(body, dict) or body.get("success") is not True or body.get("error"):
        raise TaskError("官方未确认签到成功")
    inner = body.get("data")
    if isinstance(inner, dict) and (inner.get("error") or inner.get("success") is False):
        raise TaskError("接口返回内层业务失败")
    for item in (body, inner):
        if not isinstance(item, dict):
            continue
        for field in ("nickname", "nickName", "username", "userName", "displayName", "publicUid", "uid"):
            value = item.get(field)
            text = str(value) if type(value) in (str, int) else ""
            if (text and len(text) <= 80 and not any(account[k] in text for k in FIELDS)
                    and not re.search(r"[\x00-\x1f\x7f]|(?<!\d)1[3-9]\d{9}(?!\d)|\S+@\S+", text)):
                return f"官方账号 {text} · 签到已确认"
    return "官方签到已确认"


def log_counts(title, values):
    log("=" * 60)
    log(f"📊 === {title} ===")
    log(f"📋 总数 {sum(values.values())}")
    for state, (icon, label) in STATUS.items():
        log(f"{icon} {label} {values.get(state, 0)}")
    log("=" * 60)


def run_account(number, size, row, dry, seen, opener_factory):
    start = time.monotonic()
    log(f"==== 账号 {number}/{size} 开始签到 ====")
    account, details = None, {}
    for index, step in enumerate(STEPS, 1):
        tick = time.monotonic()
        log(f"账号 {number} · 阶段 {index}/{len(STEPS)} {step} · 开始")
        try:
            if index == 1:
                account = parse_account(row)
                status, text = "success", "账号字段格式通过"
            elif account is None:
                status, text = "skipped", "前置步骤失败"
            elif dry:
                status, text = "skipped", "断网预演"
            else:
                key = (account["ole_wx_open_id"], account["shop_code"], account["city_id"])
                if key in seen:
                    status, text = "skipped", "同账号及门店已列入本轮"
                else:
                    seen.add(key)
                    status, text = "success", checkin(opener_factory(), account)
        except TaskError as exc:
            status, text = "failed", str(exc)
        elapsed = round(time.monotonic() - tick, 3)
        details[step] = {"status": status, "message": text, "durationSeconds": elapsed}
        log(f"账号 {number} · 阶段 {index}/{len(STEPS)} {step} · {STATUS[status][0]} {text} · 耗时 {elapsed:.3f} 秒")
        log(f"📊 账号 {number} · 签到进度 {index}/{len(STEPS)} ({100 * index / len(STEPS):.1f}%)")
    counts = {key: sum(i["status"] == key for i in details.values()) for key in STATUS}
    log_counts(f"账号 {number} 签到统计汇总", counts)
    elapsed = round(time.monotonic() - start, 3)
    log(f"==== 账号 {number} 签到结束 · 耗时 {elapsed:.3f} 秒 ====")
    return {"account": number, "tasks": details, "failed": bool(counts["failed"]), "elapsedSeconds": elapsed}
NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_ole_notify", file)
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
    child_env = {k: v for k, v in env.items() if not k.startswith("OLE_")}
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


def main(env=None, opener_factory=None):
    env = os.environ if env is None else env
    opener_factory = opener_factory or (lambda: request.build_opener(FixedOrigin(), request.ProxyHandler({})))
    started = datetime.now().astimezone()
    tick = time.monotonic()
    dry = env.get("OLE_DRY_RUN", "").strip().lower() in ENABLED
    log(f"==== {TITLE}开始 ====")
    log(f"🕐 开始时间 {started:%Y-%m-%d %H:%M:%S} · 运行模式 {'断网预演' if dry else '正式运行'}")
    config_error = None
    accounts = []
    try:
        accounts = account_rows(env)
        if not accounts:
            raise TaskError("请填写 OLE_ACCOUNTS，每个非空行一个账号")
    except TaskError as error_:
        config_error = str(error_)
        log(f"❌ {config_error}")
    log(f"📋 账号总数 {len(accounts)}")
    seen = set()
    results = [run_account(i, len(accounts), row, dry, seen, opener_factory) for i, row in enumerate(accounts, 1)]
    failures = sum(row["failed"] for row in results)
    signed = sum(row["tasks"]["每日签到"]["status"] == "success" for row in results)
    metrics = {step: {key: sum(row["tasks"][step]["status"] == key for row in results) for key in STATUS} for step in STEPS}
    counts = {key: sum(step[key] for step in metrics.values()) for key in STATUS}
    state = ("configuration-error" if config_error else "dry-run" if dry and not failures else
             "partial-failure" if failures and failures < len(results) else "failure" if failures else "success")
    code = 2 if config_error else int(bool(failures))
    log_counts("全任务统计汇总", counts)
    body = [f"📋 账号总数 {len(accounts)}，签到已确认 {signed}，失败 {failures}"]
    if dry:
        body.append(f"⏭️ 预演通过 {len(results) - failures}")
    if config_error:
        body.append(f"❌ {config_error}")
    for row in results:
        for step, value in row["tasks"].items():
            body.append(f"账号 {row['account']} · {step} · {STATUS[value['status']][1]} · {value['message']}")
    duration = round(time.monotonic() - tick, 3)
    body.append(f"业务用时 {duration:.3f} 秒")
    footer, _ = random_text(dry_run=dry or bool(config_error), timeout=3.0)
    notification = notify(env, "\n".join([*body, footer]), dry or bool(config_error))
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - tick, 3)
    log(f"完成时间 {finished:%Y-%m-%d %H:%M:%S} · 总耗时 {elapsed:.3f} 秒 · 通知 {notification} · 最终状态 {state}")
    print("TASK_SUMMARY=" + json.dumps({"task": TITLE, "mode": "dry-run" if dry else "live", "status": state,
        "accounts": len(accounts), "success": signed, "failed": failures, "task_details": metrics,
        "accountResults": results, "notification": notification, "elapsedSeconds": elapsed,
        "startedAt": started.isoformat(), "finishedAt": finished.isoformat(), "exitCode": code},
        ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
