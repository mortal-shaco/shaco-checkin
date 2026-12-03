#!/usr/bin/env python3
# name: PassNAT 签到
# cron: 13 1 * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 校验凭据,提交签到,查询套餐
"""使用本人 PassNAT 会话完成每日签到，输出脱敏套餐信息。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import ipaddress
import json
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from urllib import error, request


TITLE = "PassNAT 每日签到"
CATALOG_ID = "7e0ea7b66d8114d3"
ORIGIN = "https://api.passnat.com"
STEPS = ("校验凭据", "提交签到", "查询套餐")
STATUS = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
          "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"", "0", "false", "no", "off"}
SELECTORS = (CATALOG_ID, "passnat_checkin.py", "scripts/passnat_checkin.py")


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


class TaskError(RuntimeError):
    pass


class FixedOrigin(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def timestamp():
    return datetime.now().astimezone()


def log(text):
    print(f"[{timestamp():%H:%M:%S}] {text}", flush=True)


def flag(env, name):
    value = str(env.get(name) or "").strip().lower()
    if value not in ENABLED | DISABLED:
        raise TaskError(f"{name} 需要布尔开关")
    return value in ENABLED


def api_get(opener, path, auth):
    req = request.Request(ORIGIN + path, headers={"Authorization": auth, "Accept": "application/json"})
    try:
        with opener.open(req, timeout=15) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise TaskError("接口响应超过大小限制")
    except error.HTTPError as exc:
        code = exc.code
        exc.close()
        if code == 429:
            raise TaskError("接口限流，当前账号已停止") from None
        if code in (401, 403) or 300 <= code < 400:
            raise TaskError("授权失败或服务要求跳转，请在官网核对会话") from None
        raise TaskError(f"接口返回 HTTP {code}") from None
    except (OSError, ValueError):
        raise TaskError("连接异常，任务回执未确认") from None
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise TaskError("接口返回无法识别的响应") from None
    if not isinstance(data, dict) or type(data.get("code")) is not int:
        raise TaskError("接口缺少明确业务码")
    return data


def dict_value(value):
    return value if isinstance(value, dict) else {}


def natural(value):
    if type(value) is int:
        return value if 0 <= value <= 10 ** 21 else None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,21}", value):
        return int(value)
    return None


def traffic(value):
    if value is None:
        return "未返回"
    step = 0
    amount = float(value)
    labels = ("B", "KiB", "MiB", "GiB", "TiB", "PiB")
    while amount >= 1024 and step < len(labels) - 1:
        amount /= 1024
        step += 1
    return f"{amount:.2f} {labels[step]}"


def safe_label(value, secret):
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split()).strip()
    sensitive = (secret, secret.removeprefix("Bearer ").removeprefix("bearer "))
    if (not value or len(value) > 100 or any(item and item in value for item in sensitive)
            or re.search(r"(?i)\b(?:token|cookie|bearer|authorization|password)\s*[:=]", value)
            or re.search(r"(?<!\d)1\d{10}(?!\d)|\S+@\S+", value)):
        return ""
    return value


def show_profile(body, secret, number):
    info = dict_value(body)
    plan = dict_value(info.get("plan_info"))
    user = dict_value(info.get("personal_info"))
    geo = dict_value(user.get("last_login_region"))
    if not (plan or user):
        raise TaskError("套餐和用户资料未返回有效字段")
    facts = {}
    for label, value in (("套餐", plan.get("plan_name")), ("地区", " / ".join(
            part for key in ("country", "province", "city") if (part := safe_label(geo.get(key), secret)))),
            ("运营商", geo.get("ISP"))):
        if text := safe_label(value, secret):
            facts[label] = text
    allotted, addon, used, bonus = (natural(plan.get(name)) for name in (
        "plan_traffic", "addon_traffic", "used_traffic", "check_in_traffic"))
    if allotted is not None or addon is not None:
        total = (allotted or 0) + (addon or 0)
        facts["可用总流量"] = traffic(total)
        if used is not None:
            facts.update({"已用流量": traffic(used), "剩余流量": traffic(max(0, total - used))})
    if bonus is not None:
        facts["签到流量"] = traffic(bonus)
    count, limit = (natural(plan.get(key)) for key in ("tunnel_count", "tunnel_limit"))
    if count is not None and limit is not None:
        facts["隧道"] = f"{count}/{limit}"
    status = {0: "已过期", 1: "正常"}.get(natural(plan.get("plan_status")))
    if status:
        facts["套餐状态"] = status
    expiry = natural(plan.get("expire_date"))
    if expiry is not None and expiry > 0:
        try:
            facts["到期"] = datetime.fromtimestamp(expiry / 1000).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        except (OverflowError, OSError, ValueError):
            pass
    try:
        ip = ipaddress.ip_address(safe_label(geo.get("IP"), secret))
        facts["最近登录 IP"] = str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 48}", strict=False))
    except ValueError:
        pass
    for name, value in facts.items():
        log(f"账号 {number} · {name} {value}")
    return facts


def verified_auth(auth):
    if not auth or not re.fullmatch(r"[\x20-\x7e]{1,8192}", auth):
        raise TaskError("Authorization 格式无效")
    return "success", "授权字段格式通过"


def checkin(opener, auth):
    reply = api_get(opener, "/user/checkIn", auth)
    if reply["code"] == 6001:
        return "already_complete", "官方返回今日已签到"
    if reply["code"] != 10000:
        raise TaskError(f"签到未获确认（业务码 {reply['code']}）")
    data = natural(reply.get("data"))
    return "success", "签到已确认" + (f"，奖励流量 {traffic(data)}" if data is not None else "")


def profile(opener, auth, number):
    reply = api_get(opener, "/user/userInfo", auth)
    if reply["code"] != 10000:
        raise TaskError(f"套餐未获确认（业务码 {reply['code']}）")
    data = show_profile(reply.get("data"), auth, number)
    return "success", "；".join(f"{key} {value}" for key, value in data.items()) or "已确认用户资料"


def log_counts(heading, counts):
    log("=" * 60)
    log(f"📊 === {heading} ===")
    log(f"📋 总数 {sum(counts.values())}")
    for key, (icon, label) in STATUS.items():
        log(f"{icon} {label} {counts.get(key, 0)}")
    log("=" * 60)


def run_account(number, done, total, auth, dry, opener_factory):
    begin = time.monotonic()
    counts = Counter()
    phases = {}
    log(f"==== 账号 {number} 开始签到 | 账号进度 {done}/{total} ====")
    if not dry:
        opener = opener_factory()
    for i, (name, action) in enumerate(zip(STEPS, (
        lambda: verified_auth(auth), lambda: checkin(opener, auth), lambda: profile(opener, auth, number))), 1):
        tick = time.monotonic()
        log(f"账号 {number} · 阶段 {i}/{len(STEPS)} {name} · 开始")
        if counts["failed"]:
            state, detail = "skipped", "前置阶段未完成"
        elif dry and i != 1:
            state, detail = "skipped", "断网预演"
        else:
            try:
                state, detail = action()
            except TaskError as exc:
                state, detail = "failed", str(exc)
        counts[state] += 1
        seconds = round(time.monotonic() - tick, 3)
        phases[name] = {"status": state, "result": detail, "seconds": seconds}
        log(f"账号 {number} · 阶段 {i}/{len(STEPS)} {name} · {STATUS[state][0]} {detail} · 耗时 {seconds:.3f} 秒")
        log(f"📊 账号 {number} · 任务进度 {i}/{len(STEPS)} ({100*i/len(STEPS):.1f}%)")
    log_counts(f"账号 {number} 统计汇总", counts)
    duration = round(time.monotonic() - begin, 3)
    log(f"==== 账号 {number} 签到结束 · 耗时 {duration:.3f} 秒 ====")
    return {"account": number, "phases": phases, "failed": bool(counts["failed"]), "durationSeconds": duration}


NOTIFY = '''import importlib.util
from pathlib import Path
import sys
file, title = sys.argv[1:]
if file:
    sys.path.insert(0, str(Path(file).parent))
    spec = importlib.util.spec_from_file_location("ql_passnat_notify", file)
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
    if mode == "auto" and "QINGLONG_NOTIFY_SCRIPTS" in env:
        patterns = re.split(r"[,;\s]+", env["QINGLONG_NOTIFY_SCRIPTS"])
        if not any(fnmatchcase(name, pattern) for name in SELECTORS for pattern in patterns if pattern):
            return "未选中"
    if dry:
        log(body.replace("\n", " | "))
        return "断网预演"
    paths = [Path(__file__).resolve().parent, Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory))
    candidates = [str(root / "notify.py") for root in paths if (root / "notify.py").is_file()] + [""]
    child_env = {k: v for k, v in env.items() if not k.startswith("PASSNAT_")}
    for script in candidates:
        try:
            run = subprocess.run([sys.executable, "-c", NOTIFY, script, TITLE], input=body, text=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, env=child_env)
        except (OSError, subprocess.TimeoutExpired):
            return "通知失败"
        if run.returncode != 3:
            return "已发送" if run.returncode == 0 else "通知失败"
    return "通知组件不可用"


def main(env=None, opener_factory=None):
    env = os.environ if env is None else env
    opener_factory = opener_factory or (lambda: request.build_opener(FixedOrigin(), request.ProxyHandler({})))
    started, begin = timestamp(), time.monotonic()
    print(f"==== {TITLE}开始 - {started:%Y-%m-%d %H:%M:%S} ====")
    results, configuration_error, dry = [], None, False
    accounts = list(dict.fromkeys(line.strip() for line in env.get("PASSNAT_SK", "").splitlines() if line.strip()))
    try:
        dry = flag(env, "PASSNAT_DRY_RUN")
        randomize = flag(env, "RANDOM_SIGNIN")
        raw_delay = str(env.get("MAX_RANDOM_DELAY") or "0").strip()
        if not re.fullmatch(r"[0-9]{1,9}", raw_delay):
            raise TaskError("MAX_RANDOM_DELAY 须为非负整数秒")
        window = int(raw_delay) if randomize and not dry else 0
        if not accounts:
            raise TaskError("请在 PASSNAT_SK 为每个账号填写一行授权值")
    except TaskError as exc:
        configuration_error = str(exc)
    log(f"🕐 开始时间 {started:%Y-%m-%d %H:%M:%S} · 运行模式 {'断网预演' if dry else '正式运行'}")
    log(f"📋 账号总数 {len(accounts)}")
    if configuration_error:
        log(f"❌ {configuration_error}")
    else:
        order = [(random.randint(0, window) if window else 0, i, auth) for i, auth in enumerate(accounts, 1)]
        for done, (offset, index, auth) in enumerate(sorted(order), 1):
            waiting = round(max(0, begin + offset - time.monotonic()), 3)
            if waiting > 0:
                log(f"账号 {index} · 随机错峰等待 {waiting:.2f} 秒")
                time.sleep(waiting)
            results.append(run_account(index, done, len(accounts), auth, dry, opener_factory))
    metrics = {name: {key: sum(row['phases'][name]['status'] == key for row in results) for key in STATUS}
               for name in STEPS}
    counts = {key: sum(row[key] for row in metrics.values()) for key in STATUS}
    errors = sum(item["failed"] for item in results)
    status = ("configuration-error" if configuration_error else "failure" if results and errors == len(results)
              else "partial-failure" if errors else "dry-run" if dry else "success")
    code = 2 if configuration_error else int(errors > 0)
    log(f"📋 账号总数 {len(accounts)}，正式成功 {0 if dry else len(results) - errors}，"
        f"预演通过 {len(results) - errors if dry else 0}，失败 {errors}")
    log_counts("任务统计汇总", counts)
    report = f"📋 账号总数 {len(accounts)}\n✅ 业务成功 {0 if dry else len(results) - errors}\n⏭️ 预演通过 {len(results) - errors if dry else 0}\n❌ 失败 {errors}"
    report += "\n" + "\n".join(f"{name}：" + "，".join(f"{STATUS[k][1]} {n}" for k, n in row.items()) for name, row in metrics.items())
    for item in results:
        report += f"\n账号 {item['account']} · 耗时 {item['durationSeconds']:.3f} 秒"
        for name in STEPS[1:]:
            result = item['phases'][name]
            report += f"\n  {name} {STATUS[result['status']][1]} · {result['result']}"
    if configuration_error:
        report += f"\n配置错误 {configuration_error}"
    report += f"\n业务用时 {time.monotonic() - begin:.3f} 秒"
    _ql_run_footer, _ = random_text(dry_run=dry or bool(configuration_error), timeout=3.0)
    notification = notify(env, (report + "\n" + _ql_run_footer), dry or bool(configuration_error))
    finished = timestamp()
    duration = round(time.monotonic() - begin, 3)
    log(f"完成时间 {finished:%Y-%m-%d %H:%M:%S} · 总耗时 {duration:.3f} 秒 · 通知 {notification} · 最终状态 {status}")
    print("TASK_SUMMARY=" + json.dumps({"task": TITLE, "mode": "dry-run" if dry else "live", "status": status,
        "accounts": len(accounts), "failed": errors, "task_details": metrics, "accountResults": results,
        "notification": notification, "startedAt": started.isoformat(), "finishedAt": finished.isoformat(),
        "durationSeconds": duration, "exitCode": code}, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
