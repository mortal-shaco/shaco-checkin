# name: QQ 群聊每日打卡
# cron: 26 11 * * *
# SPDX-License-Identifier: MIT
# 上游：DeepSeek-V4-Pro/Group-chat-automatically-opens，plugin.py
# 上游提交：761d00cd63d571ba6f606309283820977e0d4e94

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
import contextlib
import fnmatch
import http.client
import importlib.util
import inspect
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode, urlsplit


NAME = "QQ 群聊每日打卡"
CATALOG_ID = "93d3ca97bb69ed5f"
ACCOUNT_ENV = "QQ_GROUP_SIGN_ACCOUNTS"
DRY_RUN_ENV = "QQ_GROUP_SIGN_DRY_RUN"
TIMEOUT_ENV = "QQ_GROUP_SIGN_TIMEOUT"
ON_VALUES = {"1", "true", "yes", "on"}
OFF_VALUES = {"0", "false", "no", "off"}
QL_SCRIPT_ROOTS = (Path("/ql/data/scripts"), Path("/ql/scripts"))
GROUP_ID = re.compile(r"[1-9][0-9]{4,10}")
MAX_RESPONSE_BYTES = 65536


@dataclass
class Account:
    scheme: str
    host: str
    port: Optional[int]
    groups: tuple[str, ...]
    token: str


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


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def elapsed(start):
    return round(time.monotonic() - start, 2)


def parse_account(line):
    targets, delimiter, token = line.partition("|")
    fields = [field.strip() for field in targets.split(",")]
    if not delimiter or not token.strip() or len(fields) < 2:
        raise ValueError("每行须填写网关地址、群号和访问令牌")
    gateway, *groups = fields
    if any(GROUP_ID.fullmatch(group) is None for group in groups):
        raise ValueError("群号须为 5 至 11 位且首位非零的数字")
    if any(char.isspace() or ord(char) < 32 or char == "\\" for char in gateway):
        raise ValueError("网关地址含无效字符")
    try:
        origin = urlsplit(gateway)
        host, port = origin.hostname, origin.port
    except ValueError:
        raise ValueError("网关地址或端口格式无效") from None
    if (
        not host or port == 0 or origin.username is not None
        or origin.path not in {"", "/"} or "?" in gateway or "#" in gateway
    ):
        raise ValueError("网关地址须为不含路径、认证、查询或片段的服务地址")
    loopback = host in {"127.0.0.1", "::1"}
    if origin.scheme != "https" and (origin.scheme != "http" or not loopback):
        raise ValueError("网关须使用 HTTPS，只有显式回环地址允许 HTTP")
    return Account(origin.scheme, host, port, tuple(dict.fromkeys(groups)), token)


def sign_group(account, group_id, timeout):
    # 网关原有协议以查询参数接收 access_token。直连且不跟随重定向。
    connection_type = (
        http.client.HTTPSConnection if account.scheme == "https" else http.client.HTTPConnection
    )
    try:
        query = urlencode({"access_token": account.token})
        payload = json.dumps({"group_id": group_id}).encode("utf-8")
        with contextlib.closing(connection_type(account.host, account.port, timeout=timeout)) as connection:
            connection.request(
                "POST", f"/set_group_sign?{query}", body=payload,
                headers={"Content-Type": "application/json"},
            )
            with connection.getresponse() as response:
                if response.status != 200:
                    return False, f"网关返回 HTTP {response.status}"
                expected_length = response.length
                if expected_length is not None and expected_length > MAX_RESPONSE_BYTES:
                    return False, "网关响应超出长度限制"
                body = response.read(MAX_RESPONSE_BYTES + 1)
    except TimeoutError:
        return False, "网关请求超时"
    except (OSError, ValueError, http.client.HTTPException):
        return False, "网关连接或响应读取失败"

    if len(body) > MAX_RESPONSE_BYTES:
        return False, "网关响应超出长度限制"
    if expected_length is not None and len(body) != expected_length:
        return False, "网关响应提前中断"
    try:
        result = json.loads(body)
    except (ValueError, RecursionError):
        return False, "网关响应格式错误"
    if (
        isinstance(result, dict) and result.get("status") == "ok"
        and type(result.get("retcode")) is int and result["retcode"] == 0
    ):
        return True, "群打卡成功"
    return False, "网关未确认打卡成功"


def stats_text(stats):
    return (
        f"总任务 {sum(stats.values())}，成功 {stats['success']}，"
        f"已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}"
    )


def run_account(number, line, dry_run, timeout, task_stats):
    prefix = f"账号 {number}"
    started = time.monotonic()
    stats = Counter(success=0, alreadyComplete=0, skipped=0, failed=0)
    log(f"{prefix} 阶段 1/2 校验配置")
    try:
        account = parse_account(line)
    except ValueError as exc:
        log(f"{prefix} ❌ {exc}（{elapsed(started):.2f} 秒）")
        log(f"{prefix} 结果 配置错误，{stats_text(stats)}，耗时 {elapsed(started):.2f} 秒")
        return "configuration-error"

    log(f"{prefix} ✅ 配置有效，群数 {len(account.groups)}（{elapsed(started):.2f} 秒）")
    stage = time.monotonic()
    log(f"{prefix} 阶段 2/2 群打卡")
    for index, group in enumerate(account.groups, 1):
        step = time.monotonic()
        if dry_run:
            stats["skipped"] += 1
            detail = "⏭️ 预演跳过打卡请求"
        else:
            success, message = sign_group(account, group, timeout)
            stats["success" if success else "failed"] += 1
            detail = f"{'✅' if success else '❌'} {message}"
        log(f"{prefix} 群 {index}/{len(account.groups)} {detail}（{elapsed(step):.2f} 秒）")
        if not dry_run and index < len(account.groups):
            time.sleep(2)

    log(f"{prefix} 阶段 2/2 结束（{elapsed(stage):.2f} 秒）")
    task_stats.update(stats)
    account_status = "失败" if stats["failed"] else "预演通过" if dry_run else "成功"
    log(f"{prefix} 结果 {account_status}，{stats_text(stats)}，耗时 {elapsed(started):.2f} 秒")
    return "failure" if stats["failed"] else "success"


def notification_selected():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in ON_VALUES | {"auto"}:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return True
    script = Path(__file__).absolute()
    identifiers = {CATALOG_ID}
    for root in QL_SCRIPT_ROOTS:
        if script.is_relative_to(root):
            identifiers.add(script.relative_to(root).as_posix())
    selectors = re.split(r"[,;\s]+", selection.strip())
    return any(pattern in identifiers or fnmatch.fnmatchcase(script.name, pattern) for pattern in selectors)


def find_notifier():
    ql_api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
    send = getattr(ql_api, "systemNotify", None)
    if callable(send):
        return send
    try:
        from notify import send
    except ImportError:
        pass
    else:
        if callable(send):
            return send

    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    directories = (Path(configured), *QL_SCRIPT_ROOTS) if configured else QL_SCRIPT_ROOTS
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            spec = importlib.util.spec_from_file_location("qinglong_task_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
    return None


async def await_notification(result):
    return await result


def notify_summary(offline, body):
    if offline:
        return "跳过（断网模式）"
    try:
        if not notification_selected():
            return "跳过（开关或名单未启用）"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                send = find_notifier()
                if send is None:
                    return "不可用（未找到青龙通知接口）"
                result = send(NAME, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
                if result is False:
                    return "失败"
    except (Exception, SystemExit):
        return "失败"
    return "已提交"


def main():
    print(f"========== {NAME} ==========", flush=True)
    start_time = datetime.now().astimezone()
    started = time.monotonic()
    mode = os.getenv(DRY_RUN_ENV, "0").strip().lower()
    dry_run = mode in ON_VALUES
    invalid_mode = mode not in ON_VALUES | OFF_VALUES
    unexpected_args = len(sys.argv) != 1
    raw_accounts = os.getenv(ACCOUNT_ENV, "")
    lines = [line.removesuffix("\r") for line in raw_accounts.split("\n") if line.strip()]
    log(f"开始时间 {start_time:%Y-%m-%d %H:%M:%S %z}")
    run_mode = "断网预演" if dry_run else "正式执行"
    if invalid_mode or unexpected_args:
        run_mode = "配置无效"
    log(f"运行模式 {run_mode}，账号数 {len(lines)}")

    stage = time.monotonic()
    log("阶段 1/3 读取任务配置")
    error = None
    try:
        timeout = int(os.getenv(TIMEOUT_ENV, "10"))
        if not 1 <= timeout <= 300:
            raise ValueError
    except ValueError:
        error = f"{TIMEOUT_ENV} 须为 1 至 300 的整数秒数"
    if invalid_mode:
        error = f"{DRY_RUN_ENV} 的开关值无效"
    if unexpected_args:
        error = "请通过青龙环境变量配置任务，脚本不接收命令行参数"
    if not lines and error is None:
        error = f"未设置 {ACCOUNT_ENV}"
    config_detail = f"❌ {error}" if error else "✅ 任务配置已读取"
    log(f"{config_detail}（{elapsed(stage):.2f} 秒）")

    task_stats = Counter(success=0, alreadyComplete=0, skipped=0, failed=0)
    account_results = Counter()
    stage = time.monotonic()
    log("阶段 2/3 处理账号")
    if error:
        log("⏭️ 全局配置错误，跳过账号处理")
    else:
        for number, line in enumerate(lines, 1):
            account_results[run_account(number, line, dry_run, timeout, task_stats)] += 1
    log(f"阶段 2/3 结束（{elapsed(stage):.2f} 秒）")

    succeeded = account_results["success"]
    failed = account_results["failure"] + account_results["configuration-error"]
    skipped = len(lines) - succeeded - failed
    if error or account_results["configuration-error"] == len(lines):
        status, status_text, exit_code = "configuration-error", "配置错误", 2
    elif failed:
        status, status_text = ("partial-failure", "部分失败") if succeeded else ("failure", "失败")
        exit_code = 1
    elif dry_run:
        status, status_text, exit_code = "dry-run", "预演通过", 0
    else:
        status, status_text, exit_code = "success", "打卡成功", 0

    account_stats = f"账号总数 {len(lines)}，成功 {succeeded}，失败 {failed}，跳过 {skipped}"
    stage = time.monotonic()
    log("阶段 3/3 处理任务通知")
    offline = dry_run or invalid_mode or unexpected_args
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    delivery = notify_summary(offline, (f"{status_text}\n{account_stats}\n{stats_text(task_stats)}" + "\n" + _ql_run_footer))
    log(f"通知 {delivery}（{elapsed(stage):.2f} 秒）")

    finish_time = datetime.now().astimezone()
    duration = elapsed(started)
    print("----------------------------------------", flush=True)
    log(f"任务统计 {account_stats}")
    log(f"子任务统计 {stats_text(task_stats)}")
    log(f"完成时间 {finish_time:%Y-%m-%d %H:%M:%S %z}，总耗时 {duration:.2f} 秒，通知 {delivery}")
    log(f"最终状态 {status_text}")
    summary = {
        "status": status, "dryRun": dry_run, "exitCode": exit_code,
        "accounts": {"total": len(lines), "success": succeeded, "failed": failed, "skipped": skipped},
        "tasks": {"total": sum(task_stats.values()), **task_stats},
        "durationSeconds": duration, "finishedAt": finish_time.isoformat(timespec="seconds"),
        "notification": delivery,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
