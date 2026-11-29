#!/usr/bin/env python3
# name: 蔚来每日签到
# cron: 38 10 * * *
# SPDX-License-Identifier: MIT
# 上游：daeryou1/nio-checkin-generic（checkin.py）
# https://github.com/daeryou1/nio-checkin-generic

"""蔚来账号签到。青龙默认单次运行，按北京时间记录每日签到状态。"""
# qinglong-notification-policy: begin
import fnmatch as _ql_notify_fnmatch
import os as _ql_notify_os
import re as _ql_notify_re
_ql_notify_raw = _ql_notify_os.environ.get("QINGLONG_NOTIFY")
if _ql_notify_raw is None or str(_ql_notify_raw).strip().lower() in {"", "auto"}:
    _ql_notify_selection = _ql_notify_os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if _ql_notify_selection is None:
        _ql_notify_enabled = False
    else:
        _ql_notify_selectors = [item.lower() for item in _ql_notify_re.split(r"[,;\s]+", _ql_notify_selection.strip()) if item]
        _ql_notify_identities = ('2a402fcef3686062', 'scripts/task_2a402fce.py', 'task_2a402fce.py', 'task_2a402fce')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

import argparse
import fcntl
import fnmatch
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TITLE = "蔚来每日签到"
CATALOG_ID = "2a402fcef3686062"
SCRIPT = Path(__file__).resolve()
CN_TZ = timezone(timedelta(hours=8))
ENDPOINT = "https://gateway-front-external.nio.com/moat/10086/c/award_cn/checkin"
DEFAULT_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 NIOAppCN/6.10.0 "
    "(com.do1.WeiLaiApp; build:2682; OS:iOS) webview/lg _dsbridge"
)
ALREADY_CODES = {"credit_limit_reached", "already_checked_in", "repeat_checkin"}
AUTH_CODES = {"unauthorized", "token_expired", "invalid_token", "not_login", "auth_failed"}
DONE = {"success", "already"}
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
MAX_BODY = 65536
STATUSES = {
    "success": "✅ 签到已确认",
    "already": "☑️ 今日已签到",
    "skipped": "⏭️ 离线预演通过",
    "fail": "❌ 签到未确认",
}
FINAL = {
    "success": "✅ 全部账号签到已确认",
    "partial-failure": "❌ 部分账号签到失败",
    "failure": "❌ 签到失败",
    "configuration-error": "❌ 配置错误",
    "dry-run": "⏭️ 离线预演通过",
}


def now_cn():
    return datetime.now(CN_TZ)


def log(message):
    print(f"[{now_cn():%H:%M:%S}] {message}", flush=True)


def load_settings():
    settings = {}
    path = SCRIPT.with_name(".env")
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip().startswith("NIO_"):
                settings[key.strip()] = value.strip().strip('"').strip("'")
    settings.update({key: value for key, value in os.environ.items() if key.startswith("NIO_")})
    return settings


def load_accounts(settings):
    items = []
    path = SCRIPT.with_name("accounts.json")
    if path.is_file():
        stored = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            stored = stored.get("accounts")
        if not isinstance(stored, list):
            raise ValueError("accounts.json")
        items.extend(stored)

    alias = settings.get("NIO_ALIAS", "").strip()
    for index, token in enumerate(settings.get("NIO_AUTH", "").split("\n"), 1):
        if token.strip():
            items.append({"alias": alias or f"NIO{index}", "auth": token})

    accounts = []
    seen = set()
    for item in items:
        item = item if isinstance(item, dict) else {}
        alias = item.get("alias") or item.get("name") or "NIO"
        token = item.get("auth")
        token = token.strip() if isinstance(token, str) else ""
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        elif token.lower() == "bearer":
            token = ""
        ua = item.get("ua") or settings.get("NIO_UA") or DEFAULT_UA
        valid = (
            re.fullmatch(r"[!-~]+", token) is not None
            and isinstance(ua, str)
            and re.fullmatch(r"[ -~]+", ua) is not None
            and bool(ua.strip())
        )
        if valid and token in seen:
            continue
        if valid:
            seen.add(token)
        accounts.append({
            "alias": alias if isinstance(alias, str) else "NIO",
            "auth": f"Bearer {token}" if token else "",
            "ua": ua,
            "valid": valid,
        })
    return accounts


def data_directory(settings):
    configured = settings.get("NIO_DATA_DIR", "").strip()
    if not configured:
        path = SCRIPT.with_name("config.json")
        if path.is_file():
            config = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(config, dict) or not isinstance(config.get("data_dir", ""), str):
                raise ValueError("config.json")
            configured = config.get("data_dir", "").strip()
    return Path(configured) if configured else SCRIPT.with_name("data")


def state_path(directory, account):
    key = hashlib.sha256(account["auth"].encode("utf-8")).hexdigest()
    return directory / f"state-{key}.json"


def read_state(path):
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(obj, dict):
        raise ValueError("状态文件格式错误")
    return obj


def write_json(path, value):
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_checkin(account):
    query = urllib.parse.urlencode({"app_id": "10086", "timestamp": int(time.time())})
    request = urllib.request.Request(
        f"{ENDPOINT}?{query}",
        data=b"event=checkin",
        method="POST",
        headers={
            "Authorization": account["auth"],
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": account["ua"],
        },
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=8) as response:
            return response.status, response.read(MAX_BODY + 1), ""
    except urllib.error.HTTPError as exc:
        retry = exc.headers.get("Retry-After", "") if exc.headers else ""
        exc.close()
        return exc.code, b"", retry
    except (OSError, http.client.HTTPException, ValueError):
        return None, b"", ""


def safe_stat(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,16}", value):
        value = int(value)
    if type(value) is int and 0 <= value < 2**53:
        return value
    return None


def safe_identity(value, secrets):
    if type(value) is int and 0 <= value < 2**53:
        value = str(value)
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        return None
    if not value.isprintable() or re.search(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)", value):
        return None
    if re.search(r"\bbearer\b|\b(?:token|cookie|session|device_?id)\s*[=:]", value, re.I):
        return None
    if any(secret in value for secret in secrets):
        return None
    return value


def parse_response(status, body, secrets):
    if status in (401, 403):
        return "fail", "认证失败，请重新获取凭据", {}, None
    if status != 200:
        detail = "网络请求失败或超时" if status is None else f"签到接口返回 HTTP {status}"
        return "fail", detail, {}, None
    if len(body) > MAX_BODY:
        return "fail", "签到响应超过大小限制", {}, None
    try:
        obj = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        return "fail", "签到响应无法解析", {}, None
    if not isinstance(obj, dict):
        return "fail", "签到响应结构无效", {}, None

    data = obj.get("data")
    data = data if isinstance(data, dict) else {}
    identity_sources = (data.get("user"), data.get("account"), data.get("profile"), data, obj)
    identity = next((
        safe for source in identity_sources if isinstance(source, dict)
        for key in ("nickname", "nickName", "username", "userName", "display_name", "displayName",
                    "public_uid", "publicUid")
        if (safe := safe_identity(source.get(key), secrets)) is not None
    ), None)
    code = obj.get("result_code")
    code = code if isinstance(code, str) else ""
    if code in AUTH_CODES:
        return "fail", "认证失败，请重新获取凭据", {}, identity
    if code in ALREADY_CODES:
        kind = "already"
    elif code == "success" or data.get("checked_in") is True:
        kind = "success"
    else:
        return "fail", "业务响应未确认签到", {}, identity

    sources = (data.get("stats"), data, obj)
    counts = {}
    for name, keys in (
        ("streak", ("continuous_checkin_days", "continuous_days", "consecutive")),
        ("total", ("accumulate_days", "total_days", "accumulateDays", "total")),
    ):
        for source in sources:
            if isinstance(source, dict):
                count = next((n for key in keys if (n := safe_stat(source.get(key))) is not None), None)
                if count is not None:
                    counts[name] = count
                    break

    return kind, "接口已确认签到状态", counts, identity


def do_checkin(account, secrets):
    for attempt in range(1, 4):
        start = time.monotonic()
        status, body, retry = request_checkin(account)
        result = parse_response(status, body, secrets)
        kind, detail, _, _ = result
        icon = "⚠️" if status == 429 else STATUSES[kind].split()[0]
        log(f"  {icon} 请求 {attempt}/3 · {detail} · 耗时 {time.monotonic() - start:.2f} 秒")
        if status != 429 or attempt == 3:
            return result
        wait = min(120, max(1, int(retry))) if re.fullmatch(r"[0-9]{1,9}", retry) else 60
        log(f"  ⚠️ 服务端限流，{wait} 秒后重试")
        time.sleep(wait)


def run_account(account, directory, dry_run, force, secrets):
    if not account["valid"]:
        return "fail", "凭据为空或请求头格式无效", {}, None
    if dry_run:
        return "skipped", "凭据格式通过，未调用签到接口", {}, None
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = state_path(directory, account)
        fd = os.open(path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(fd, "r+b") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return "fail", "该账号已有签到进程，已避免并发提交", {}, None
            previous = read_state(path)
            day = now_cn().date().isoformat()
            if not force and previous.get("day") == day and previous.get("status") in DONE:
                counts = {key: value for key in ("streak", "total")
                          if (value := safe_stat(previous.get(key))) is not None}
                return "already", "当天已有本地确认记录", counts, None
            kind, detail, counts, identity = do_checkin(account, secrets)
            same_day = previous.get("day") == day
            preserve = same_day and previous.get("status") in DONE and kind == "fail"
            if not preserve:
                state = {
                    "day": day,
                    "status": kind,
                    "last_run": now_cn().isoformat(timespec="seconds"),
                    "attempts": ((safe_stat(previous.get("attempts")) or 0) if same_day else 0) + 1,
                    "fail_streak": (safe_stat(previous.get("fail_streak")) or 0) + 1 if kind == "fail" else 0,
                    **counts,
                }
                try:
                    write_json(path, state)
                except OSError:
                    log("  ⚠️ 无法保存去重记录，签到结果以接口确认为准")
            return kind, detail, counts, identity
    except (OSError, ValueError, RecursionError):
        return "fail", "无法读取签到状态或建立账号锁", {}, None


def write_heartbeat(directory, accounts, secrets):
    rows = []
    for index, account in enumerate(accounts, 1):
        saved = {}
        if account["valid"]:
            try:
                saved = read_state(state_path(directory, account))
            except (OSError, ValueError, RecursionError):
                pass
        row = {key: saved.get(key) for key in ("day", "status", "streak", "total", "last_run")}
        row["alias"] = safe_identity(account["alias"], secrets) or f"NIO{index}"
        row["fail_streak"] = saved.get("fail_streak", 0)
        rows.append(row)
    try:
        write_json(directory / "heartbeat.json", {
            "updated": now_cn().isoformat(timespec="seconds"), "accounts": rows,
        })
    except OSError:
        log("⚠️ 无法保存心跳文件")


def notification_enabled():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in OFF:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ON
    names = {CATALOG_ID, SCRIPT.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            names.add(SCRIPT.relative_to(root).as_posix())
        except ValueError:
            continue
    return any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in re.split(r"[,;\s]+", selection) if pattern
        for name in names
    )


NOTIFY_PYTHON = """
import importlib.util
import json
import sys

try:
    if sys.argv[1]:
        spec = importlib.util.spec_from_file_location("notify", sys.argv[1])
        module = importlib.util.module_from_spec(spec)
        sys.modules["notify"] = module
        spec.loader.exec_module(module)
    else:
        import notify as module
    send = getattr(module, "send", None)
    if not callable(send):
        sys.exit(2)
except Exception:
    sys.exit(2)

try:
    title, body = json.load(sys.stdin)
    if send(title, body) is False:
        sys.exit(1)
except Exception:
    sys.exit(1)
"""

NOTIFY_JAVASCRIPT = """
const fs = require("fs");
let moduleApi;
try {
    moduleApi = require(process.argv[1]);
    if (typeof moduleApi.sendNotify !== "function") process.exit(2);
} catch {
    process.exit(2);
}
const [title, body] = JSON.parse(fs.readFileSync(0, "utf8"));
Promise.resolve().then(() => moduleApi.sendNotify(title, body)).then(
    result => { if (result === false) process.exitCode = 1; },
    () => { process.exitCode = 1; }
);
"""


def notify_summary(body, dry_run):
    if dry_run:
        return "离线预演，未调用通知"
    if not notification_enabled():
        return "未启用"
    directories = []
    configured = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        directories.append(Path(configured).resolve())
    directories.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
    commands = [[sys.executable, "-c", NOTIFY_PYTHON, ""]]
    commands.extend(
        [sys.executable, "-c", NOTIFY_PYTHON, str(directory / "notify.py")]
        for directory in directories if (directory / "notify.py").is_file()
    )
    commands.extend(
        ["node", "-e", NOTIFY_JAVASCRIPT, str(directory / "sendNotify.js")]
        for directory in directories if (directory / "sendNotify.js").is_file()
    )
    environment = {key: value for key, value in os.environ.items() if not key.startswith("NIO_")}
    for command in commands:
        try:
            sent = subprocess.run(
                command, input=json.dumps([TITLE, body]), text=True, env=environment,
                cwd=SCRIPT.parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.TimeoutExpired):
            return "发送失败"
        if sent.returncode != 2:
            return "发送完成" if sent.returncode == 0 else "发送失败"
    return "通知组件不可用"


def offline_self_test():
    cases = (
        (200, b'{"result_code":"success","data":{"stats":{"continuous_checkin_days":12}}}', "success"),
        (200, b'{"result_code":"credit_limit_reached"}', "already"),
        (200, b'{"data":{"checked_in":true}}', "success"),
        (200, b'{"data":{"checked_in":1}}', "fail"),
        (200, b'{"result_code":"token_expired","data":{"checked_in":true}}', "fail"),
        (401, b'{}', "fail"),
        (429, b'{}', "fail"),
        (500, b'{"result_code":"already_checked_in"}', "fail"),
        (200, b'invalid', "fail"),
        (200, b' ' * (MAX_BODY + 1), "fail"),
    )
    for index, (status, body, expected) in enumerate(cases, 1):
        if parse_response(status, body, ())[0] != expected:
            log(f"❌ 自检用例 {index} 未通过")
            return 1
    log("✅ 自检全部通过（未发送任何网络请求）")
    return 0


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("命令参数无效，请运行 --help 查看用法")


def main():
    started = now_cn()
    begin = time.monotonic()
    dry_run = os.environ.get("NIO_DRY_RUN", "").strip().lower() in ON
    parser = ArgumentParser(description=TITLE)
    parser.add_argument("--once", action="store_true", help="单次执行，默认行为")
    parser.add_argument("--force", action="store_true", help="忽略当天的本地签到确认记录")
    parser.add_argument("--account", metavar="别名", help="只处理指定别名")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--list", action="store_true", help="本地查看账号状态")
    modes.add_argument("--self-test", action="store_true", help="离线检查业务响应解析")

    problem = None
    accounts = []
    secrets = set()
    directory = None
    try:
        args = parser.parse_args()
        if args.self_test:
            return offline_self_test()
        settings = load_settings()
        dry_run = settings.get("NIO_DRY_RUN", "").strip().lower() in ON
        configured_accounts = load_accounts(settings)
        secrets = {account["auth"][7:] for account in configured_accounts if account["auth"]}
        accounts = [account for account in configured_accounts
                    if args.account is None or args.account == account["alias"]]
        if not dry_run or args.list:
            directory = data_directory(settings)
        if not accounts:
            problem = "未找到账号，请检查 NIO_AUTH 或账号别名"
    except (OSError, ValueError, RecursionError):
        problem = "无法载入本地配置或命令参数，请检查设置"

    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 {started.isoformat(timespec='seconds')} | "
        f"模式 {'离线预演' if dry_run else '正式签到'} | 账号 {len(accounts)} 个")
    stage = time.monotonic()
    if problem:
        log(f"[阶段 1] 读取配置 ❌ {problem} · 耗时 {time.monotonic() - begin:.2f} 秒")
    else:
        log(f"[阶段 1] 读取配置 ✅ · 耗时 {time.monotonic() - begin:.2f} 秒")

    if not problem and args.list:
        for index, account in enumerate(accounts, 1):
            alias = safe_identity(account["alias"], secrets) or f"NIO{index}"
            state = {}
            if account["valid"]:
                try:
                    state = read_state(state_path(directory, account))
                except (OSError, ValueError, RecursionError):
                    log(f"账号 {index}（{alias}） · 无法读取状态")
                    continue
            status = state.get("status")
            label = STATUSES.get(status, "暂无签到记录") if isinstance(status, str) else "暂无签到记录"
            if not account["valid"]:
                label = "凭据格式无效"
            log(f"账号 {index}（{alias}） · {label}")
        return 0 if all(account["valid"] for account in accounts) else 1

    totals = dict.fromkeys(STATUSES, 0)
    log("[阶段 2] 逐账号处理")
    processed = 0
    try:
        if not problem:
            for index, account in enumerate(accounts, 1):
                step = time.monotonic()
                log(f"  [阶段 2.{index}] 账号 {index} · 校验凭据与签到状态")
                kind, detail, counts, identity = run_account(
                    account, directory, dry_run, args.force, secrets,
                )
                totals[kind] += 1
                processed += 1
                if identity is not None:
                    log(f"  账号 {index} · 接口身份 {identity}")
                if "streak" in counts:
                    detail += f" · 连续 {counts['streak']} 天"
                if "total" in counts:
                    detail += f" · 累计 {counts['total']} 天"
                log(f"  {STATUSES[kind]} · {detail}")
                log(f"  账号 {index} 小计 · 总任务 1 | 成功 {int(kind == 'success')} | "
                    f"已完成 {int(kind == 'already')} | 跳过 {int(kind == 'skipped')} | "
                    f"失败 {int(kind == 'fail')} | 耗时 {time.monotonic() - step:.2f} 秒")
            if not dry_run:
                write_heartbeat(directory, accounts, secrets)
    except KeyboardInterrupt:
        pending = len(accounts) - processed
        totals["fail"] += max(1, pending)
        log("❌ 执行中断，剩余账号未确认")

    log(f"[阶段 2] 处理结束 · 耗时 {time.monotonic() - stage:.2f} 秒")
    successful = totals["success"] + totals["already"]
    failed = totals["fail"]
    if problem:
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if successful or totals["skipped"] else "failure"
    else:
        status = "dry-run" if dry_run else "success"

    stage = time.monotonic()
    body = (f"{FINAL[status]}\n账号总数 {len(accounts)}，成功 {successful}，"
            f"失败 {failed}，预演跳过 {totals['skipped']}。")
    try:
        notification = notify_summary(body, dry_run)
    except (OSError, ValueError, KeyboardInterrupt):
        notification = "发送失败"
    log(f"[阶段 3] 通知 · {notification} · 耗时 {time.monotonic() - stage:.2f} 秒")

    finished = now_cn()
    elapsed = round(time.monotonic() - begin, 2)
    print("----------------------------------------", flush=True)
    log(f"账号统计 · 总数 {len(accounts)} | 成功 {successful} | 失败 {failed} | 跳过 {totals['skipped']}")
    log(f"子任务统计 · 总数 {sum(totals.values())} | 成功 {totals['success']} | "
        f"已完成 {totals['already']} | 跳过 {totals['skipped']} | 失败 {failed}")
    log(f"总耗时 {elapsed:.2f} 秒 | 完成时间 {finished.isoformat(timespec='seconds')} | 通知 {notification}")
    log(f"最终状态 · {FINAL[status]}")
    print("TASK_SUMMARY=" + json.dumps({
        "status": status, "mode": "dry-run" if dry_run else "live",
        "totalAccounts": len(accounts), "successAccounts": successful, "failedAccounts": failed,
        "skippedAccounts": totals["skipped"], "tasks": totals,
        "elapsedSeconds": elapsed, "finishedAt": finished.isoformat(timespec="seconds"),
        "notification": notification,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    return 0 if status in ("success", "dry-run") else 1


if __name__ == "__main__":
    sys.exit(main())
