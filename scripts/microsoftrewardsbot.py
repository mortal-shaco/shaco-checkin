#!/usr/bin/env python3
# name: Microsoft Rewards 积分与任务查询
# cron: 28 8 * * *
# qinglong-notification-tasks: 积分余额,每日任务状态,打卡卡片状态,更多活动状态,搜索积分进度
# SPDX-License-Identifier: MIT
# 改编自 gitlab.com/haigamingP/1 的 MicrosoftRewardsBot.py
# 上游提交 3f67995bba2c9907ad2b24f5c6b9f1663d1d1da0

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import builtins
import contextlib
import fnmatch
import importlib
import importlib.util
import inspect
import json
import os
import re
import time
import unicodedata
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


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


TITLE = "Microsoft Rewards 积分与任务查询"
CATALOG_ID = "d2afa90a43ffce66"
COOKIE_ENV = "MS_REWARDS_COOKIE"
DRY_RUN_ENV = "MS_REWARDS_DRY_RUN"
DASHBOARD_URL = "https://rewards.microsoft.com/dashboard"
MAX_PAGE_BYTES = 8 * 1024 * 1024
HTTP_TIMEOUT = 12
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "already_complete": "☑️", "skipped": "⏭️", "failed": "❌"}
COUNTS = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
TASKS = ("积分余额", "每日任务状态", "打卡卡片状态", "更多活动状态", "搜索积分进度")
COOKIE_PAIR = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+=(?:\"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*\"|[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*)")
DASHBOARD_START = re.compile(r"\bvar\s+dashboard\s*=\s*")
DASHBOARD_END = re.compile(r"\s*;\s*appDataModule\.constant\(\s*['\"]prefetchedDashboard['\"]\s*,\s*dashboard\s*\)")


class BusinessError(Exception):
    """只使用预定义的安全错误文案。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_time():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def stage_log(number, status, message, started):
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] [{number}] {ICONS[status]} {message}（{time.monotonic() - started:.2f} 秒）")


def read_accounts(raw):
    accounts = []
    seen = set()
    for line in raw.split("\n"):
        line = line.rstrip("\r").strip(" \t")
        if not line:
            continue
        pairs = [pair.strip(" \t") for pair in line.split(";")]
        if any(not COOKIE_PAIR.fullmatch(pair) for pair in pairs) or not any(
            pair.partition("=")[2].strip('"') for pair in pairs
        ):
            accounts.append(None)
            continue
        header = "; ".join(pairs)
        if header not in seen:
            accounts.append(header)
            seen.add(header)
    return accounts


def fetch_dashboard(cookie):
    # 只向固定的微软 Rewards 主机提交凭据，不跟随登录或市场跳转。
    opener = build_opener(ProxyHandler({}), NoRedirect())
    url = DASHBOARD_URL
    deadline = time.monotonic() + HTTP_TIMEOUT
    for attempt in range(2):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise BusinessError("读取面板超时")
        request = Request(url, headers={"Accept": "text/html", "Cookie": cookie}, method="GET")
        try:
            with opener.open(request, timeout=remaining) as response:
                if response.status != 200:
                    raise BusinessError(f"面板返回 HTTP {response.status}")
                if response.headers.get_content_type() != "text/html":
                    raise BusinessError("面板未返回网页")
                charset = response.headers.get_content_charset() or "utf-8"
                page = bytearray()
                while len(page) <= MAX_PAGE_BYTES:
                    if time.monotonic() >= deadline:
                        raise BusinessError("读取面板超时")
                    chunk = response.read1(min(65_536, MAX_PAGE_BYTES + 1 - len(page)))
                    if not chunk:
                        break
                    page.extend(chunk)
                if len(page) > MAX_PAGE_BYTES:
                    raise BusinessError("面板响应超过大小限制")
            break
        except HTTPError as error:
            with error:
                location = error.headers.get("Location", "")
                if error.code in {301, 302, 303, 307, 308}:
                    if attempt == 0 and location in {"/dashboard/", DASHBOARD_URL + "/"}:
                        url = DASHBOARD_URL + "/"
                        continue
                    raise BusinessError("面板跳转到其他页面，请在浏览器确认登录和地区状态") from None
                if error.code in {401, 403}:
                    raise BusinessError("Rewards 拒绝访问，请检查会话或账号状态") from None
                raise BusinessError(f"面板返回 HTTP {error.code}") from None
        except TimeoutError:
            raise BusinessError("读取面板超时") from None
        except (HTTPException, OSError, ValueError):
            raise BusinessError("读取 Rewards 面板失败") from None
    return parse_dashboard(page, charset)


def parse_dashboard(page, charset):
    try:
        document = page.decode(charset)
        match = DASHBOARD_START.search(document)
        if match:
            dashboard, end = json.JSONDecoder().raw_decode(document, match.end())
            if isinstance(dashboard, dict) and DASHBOARD_END.match(document, end):
                return dashboard
    except (ValueError, LookupError, RecursionError):
        pass
    raise BusinessError("未找到预期的 Rewards 面板数据，请检查会话及页面格式")


def nonnegative_int(value):
    return type(value) is int and value >= 0


def read_identity(user_status, cookie):
    # 只使用明确标记为公开身份的字段，保留返回值原样。
    fields = ("displayName", "nickname", "userName", "username", "publicUid")
    secret_values = [pair.partition("=")[2].strip('"') for pair in cookie.split("; ")]
    for profile in (user_status, user_status.get("profile")):
        if not isinstance(profile, dict):
            continue
        for field in fields:
            value = profile.get(field)
            if field == "publicUid" and nonnegative_int(value):
                value = str(value)
            if not isinstance(value, str) or not value.strip() or len(value) > 120:
                continue
            if re.search(r"[^\s@]+@[^\s@]+", value) or any(unicodedata.category(char)[0] == "C" for char in value):
                continue
            if any(unicodedata.category(char) in {"Zl", "Zp"} for char in value):
                continue
            if re.fullmatch(r"[+\d().\-\s]+", value) and sum(char.isdigit() for char in value) >= 7:
                if field != "publicUid" or not value.isascii() or not value.isdecimal():
                    continue
            if any(secret and (secret == value or (len(secret) >= 8 and secret in value)) for secret in secret_values):
                continue
            return value
    return None


def offer_state(record):
    if not isinstance(record, dict) or type(record.get("complete")) is not bool:
        raise BusinessError("缺少有效完成状态")
    if record["complete"]:
        return "already_complete", "已完成"
    return "success", "待完成"


def punch_state(record):
    if not isinstance(record, dict) or "parentPromotion" not in record or "childPromotions" not in record:
        raise BusinessError("打卡卡片格式异常")
    parent = record["parentPromotion"]
    children = record["childPromotions"]
    if parent is None or children is None:
        return "skipped", "活动未开放"
    state, message = offer_state(parent)
    if not isinstance(children, list):
        raise BusinessError("子活动格式异常")
    completed = sum(offer_state(child)[0] == "already_complete" for child in children)
    return state, f"{message}，子活动已完成 {completed}/{len(children)}"


def search_states(user_status):
    counters = user_status.get("counters")
    if not isinstance(counters, dict):
        raise BusinessError("缺少搜索积分计数")
    return [
        (label, counters[key])
        for key, label in (("pcSearch", "桌面与 Edge"), ("mobileSearch", "移动端"))
        if key in counters
    ]


def search_state(record):
    label, counters = record
    if not isinstance(counters, list):
        raise BusinessError(f"{label}计数格式异常")
    if not counters:
        return "skipped", f"{label}未开放搜索积分"
    current = target = 0
    for counter in counters:
        if not isinstance(counter, dict):
            raise BusinessError(f"{label}计数格式异常")
        progress = counter.get("pointProgress")
        maximum = counter.get("pointProgressMax")
        if not nonnegative_int(progress) or not nonnegative_int(maximum) or progress > maximum:
            raise BusinessError(f"{label}计数无效")
        current += progress
        target += maximum
    if target == 0:
        return "skipped", f"{label}未开放搜索积分"
    return ("already_complete" if current == target else "success"), f"{label} {current}/{target} 积分"


def today_offers(dashboard):
    daily = dashboard.get("dailySetPromotions")
    if not isinstance(daily, dict):
        raise BusinessError("缺少每日任务列表")
    return daily.get(datetime.now().strftime("%m/%d/%Y"), [])


def count_text(counts):
    return "，".join(f"{ICONS[state]} {title} {counts[state]}" for state, title in COUNTS.items())


def batch(number, title, records, process):
    if not isinstance(records, list):
        raise BusinessError("活动列表格式异常")
    started = time.monotonic()
    total = len(records)
    stamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{stamp}] [{number}] {title}计划查询 {total} 项")
    if not total:
        print(f"[{stamp}] [{number}] {title}进度 0/0（0%，{time.monotonic() - started:.2f} 秒）")
        return "skipped", "面板未提供当前条目"
    counts = dict.fromkeys(COUNTS, 0)
    messages = []
    for index, record in enumerate(records, 1):
        item_start = time.monotonic()
        try:
            state, message = process(record)
        except BusinessError as error:
            state, message = "failed", str(error)
        stage_log(f"{number}.{index}", state, message, item_start)
        counts[state] += 1
        if process is search_state:
            messages.append(message)
        if index % 10 == 0 or index == total:
            stamp = datetime.now().strftime("%H:%M:%S")
            elapsed = time.monotonic() - started
            print(f"[{stamp}] [{number}] {title}进度 {index}/{total}（{index / total:.0%}，{elapsed:.2f} 秒）")
    state = next(state for state in ("failed", "success", "already_complete", "skipped") if counts[state])
    if process is search_state:
        return state, "，".join(messages)
    return state, (
        f"共 {total} 项，已完成 {counts['already_complete']}，待完成 {counts['success']}，"
        f"未开放 {counts['skipped']}，状态异常 {counts['failed']}"
    )


def run_account(cookie, dry_run):
    balance_start = time.monotonic()
    if cookie is None:
        balance = ("failed", f"{COOKIE_ENV} 行格式无效")
    elif dry_run:
        balance = ("skipped", "Cookie 格式检查通过，未访问面板")
    else:
        try:
            dashboard = fetch_dashboard(cookie)
            user_status = dashboard.get("userStatus")
            points = user_status.get("availablePoints") if isinstance(user_status, dict) else None
            if not nonnegative_int(points):
                raise BusinessError("缺少有效的可用积分余额")
        except BusinessError as error:
            balance = ("failed", str(error))
        else:
            balance = ("success", f"可用积分 {points}")
            identity = read_identity(user_status, cookie)
            if identity is not None:
                stage_log(1, "success", f"Rewards 账号标识 {identity}", balance_start)
    stage_log(1, balance[0], f"{TASKS[0]} · {balance[1]}", balance_start)
    results = [balance]
    if balance[0] != "success":
        reason = "断网预演" if dry_run and cookie is not None else "积分面板未通过核验"
        for number, title in enumerate(TASKS[1:], 2):
            stage_log(number, "skipped", f"{title} · {reason}", time.monotonic())
            results.append(("skipped", reason))
        return results

    groups = (
        (lambda: today_offers(dashboard), offer_state),
        (lambda: dashboard.get("punchCards"), punch_state),
        (lambda: dashboard.get("morePromotions"), offer_state),
        (lambda: search_states(user_status), search_state),
    )
    for number, (title, (records, check)) in enumerate(zip(TASKS[1:], groups), 2):
        started = time.monotonic()
        try:
            state, message = batch(number, title, records(), check)
        except BusinessError as error:
            state, message = "failed", str(error)
        stage_log(number, state, f"{title} · {message}", started)
        results.append((state, message))
    return results


def notification_enabled():
    gate = os.environ.get("QINGLONG_NOTIFY", "").strip().lower() or "auto"
    if gate not in TRUE_VALUES | {"auto"}:
        return False
    selected = os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if selected is None:
        return gate in TRUE_VALUES
    path = Path(__file__).absolute()
    names = {CATALOG_ID, path.name, path.stem, f"scripts/{path.name}"}
    for parent in path.parents:
        if parent.name == "scripts":
            relative = path.relative_to(parent).as_posix()
            names.update({relative, f"scripts/{relative}"})
            break
    patterns = filter(None, re.split(r"[,;\s]+", selected.lower()))
    return any(fnmatch.fnmatchcase(name.lower(), pattern) for pattern in patterns for name in names)


def notification_method():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except ImportError:
            pass
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    try:
        send = getattr(importlib.import_module("notify"), "send", None)
    except ImportError:
        send = None
    if callable(send):
        return send
    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    custom = os.environ.get("QINGLONG_NOTIFY_DIR")
    if custom:
        folders.insert(0, Path(custom))
    for folder in folders:
        path = folder / "notify.py"
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("_ql_notify", path)
        if spec is not None and spec.loader is not None:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
    return None


async def await_delivery(result):
    return await result


def deliver_notification(dry_run, body):
    if dry_run:
        return "断网预演未发送"
    if not notification_enabled():
        return "未启用"
    try:
        # 面板辅助模块可能自行打印正文、传输响应或鉴权错误。
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                send = notification_method()
                if send is None:
                    return "通知渠道不可用"
                result = send(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_delivery(result))
        if result is False:
            return "发送失败"
    except (Exception, SystemExit):
        return "发送失败"
    return "已发送"


def main():
    started = time.monotonic()
    mode = os.environ.get(DRY_RUN_ENV, "0").strip().lower()
    dry_run = mode in TRUE_VALUES
    valid_mode = mode in TRUE_VALUES | FALSE_VALUES
    error = ""
    if not valid_mode:
        error = f"{DRY_RUN_ENV} 开关格式无效"
    accounts = read_accounts(os.environ.get(COOKIE_ENV, ""))
    if not error and not accounts:
        error = f"未配置 {COOKIE_ENV}"

    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{local_time()}")
    print(f"运行模式：{'断网预演' if dry_run else '实际查询' if valid_mode else '配置检查'}")
    print(f"账号数量：{len(accounts)}")

    account_counts = dict.fromkeys(COUNTS, 0)
    task_details = {name: dict.fromkeys(COUNTS, 0) for name in TASKS}
    safe_results = []
    active_accounts = [] if error else accounts
    if error:
        stage_log(0, "failed", error, started)
        account_counts["skipped"] = len(accounts)
        for counts in task_details.values():
            counts["skipped"] = len(accounts)
    for index, cookie in enumerate(active_accounts, 1):
        account_start = time.monotonic()
        print(f"==== 账号 {index}/{len(accounts)} 开始 ====")
        results = run_account(cookie, dry_run)
        counts = dict.fromkeys(COUNTS, 0)
        for name, (state, _) in zip(TASKS, results):
            task_details[name][state] += 1
            counts[state] += 1
        state = next(key for key in ("failed", "success", "already_complete", "skipped") if counts[key])
        account_counts[state] += 1
        print(f"账号任务共 {len(results)} 项，{count_text(counts)}，耗时 {time.monotonic() - account_start:.2f} 秒")
        print(f"==== 账号 {index}/{len(accounts)} 完成 ====")
        safe_results.append(f"账号 {index} · " + "；".join(
            f"{name} {message}" for name, (_, message) in zip(TASKS, results)
        ))

    exit_code = int(bool(error or account_counts["failed"]))
    if error:
        status = "configuration-error"
        final_status = error
    elif exit_code:
        status = "partial-failure" if account_counts["success"] else "failure"
        final_status = "断网预演配置检查失败" if dry_run else "有账号查询失败"
    elif dry_run:
        status = "dry-run"
        final_status = "断网预演通过"
    else:
        status = "success"
        final_status = "Microsoft Rewards 查询成功"

    task_counts = {state: sum(counts[state] for counts in task_details.values()) for state in COUNTS}
    account_line = f"账号统计 · 总数：{len(accounts)}，{count_text(account_counts)}"
    task_line = f"任务统计 · 总数：{sum(task_counts.values())}，{count_text(task_counts)}"
    task_lines = [f"{name} · {count_text(task_details[name])}" for name in TASKS]
    offline = dry_run or not valid_mode
    footer, _ = random_text(dry_run=offline)
    body = "\n".join([account_line, *task_lines, *safe_results, final_status, footer])
    notification = deliver_notification(offline, body)

    print("📊 === 汇总统计 ===")
    print(account_line)
    print(task_line)
    for line in task_lines:
        print(line)
    print(f"总耗时：{time.monotonic() - started:.2f} 秒")
    print(f"完成时间：{local_time()}")
    print(f"最终状态：{final_status}")
    print(f"通知状态：{notification}")
    summary = {
        "status": status,
        "dry_run": dry_run,
        "accounts": len(accounts),
        "succeeded": account_counts["success"],
        "already_complete": account_counts["already_complete"],
        "skipped": account_counts["skipped"],
        "failed": account_counts["failed"],
        "exit_code": exit_code,
        "task_details": task_details,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
