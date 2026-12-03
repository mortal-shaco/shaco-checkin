#!/usr/bin/env python3
# name: 快手奖励任务
# cron: 22 8,14,20 * * *
# qinglong-notification-tasks: 奖励状态查询
"""Read-only Kuaishou reward status for Qinglong.

name: 快手奖励任务
cron: 22 8,14,20 * * *
new Env('快手奖励任务')
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import builtins
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.request
import time
from datetime import datetime
from pathlib import Path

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

ENDPOINT = "https://api.kuaishouzt.com/rest/zt/appsupport/yoda/accelerate/info"
MAX_RESPONSE_BYTES = 1024 * 1024
FALSE_VALUES = {"0", "false", "no", "off"}
NOTIFY_TITLE = "快手奖励任务"
VISIBLE_KEYS = {
    "balance", "cash", "coin", "coins", "signed", "signStatus", "taskStatus",
    "todayCoin", "totalCash", "totalCoin", "userName",
}


def enabled(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def emit(event: str, **fields: object) -> None:
    print(json.dumps({"event": event, **fields}, ensure_ascii=False, separators=(",", ":")))


def notification_enabled() -> bool:
    return os.environ.get("QINGLONG_NOTIFY", "1").strip().lower() not in FALSE_VALUES


def load_notify_sender():
    try:
        from notify import send  # type: ignore

        return send
    except Exception:
        pass
    candidates: list[Path] = []
    custom_dir = os.environ.get("QINGLONG_NOTIFY_DIR", "").strip()
    if custom_dir:
        candidates.append(Path(custom_dir) / "notify.py")
    candidates.extend((Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")))
    for candidate in candidates:
        if not candidate.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("qinglong_kuaishou_notify", candidate)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                sender = getattr(module, "send", None)
                if callable(sender):
                    return sender
        except Exception:
            continue
    return None


def notify_summary(body: str, dry_run: bool) -> str:
    if not notification_enabled():
        return "⏭️ 已关闭"
    if dry_run:
        return "⏭️ 预演不推送"
    system_notify = getattr(getattr(builtins, "QLAPI", None), "systemNotify", None)
    if callable(system_notify):
        try:
            result = system_notify({"title": NOTIFY_TITLE, "content": body})
            if isinstance(result, dict) and result.get("code") == 200:
                return "✅ 青龙任务总结已推送"
        except Exception:
            pass
        print("青龙面板通知失败，请检查面板通知配置。", file=sys.stderr)
        return "⚠️ 推送失败"
    sender = load_notify_sender()
    if sender is None:
        print("未找到青龙 notify.py，已跳过任务总结推送", file=sys.stderr)
        return "⚠️ 未找到通知组件"
    try:
        sender(NOTIFY_TITLE, body)
        return "ℹ️ 已调用青龙通知组件"
    except Exception:
        print("青龙任务总结推送失败，不改变任务执行结果", file=sys.stderr)
        return "⚠️ 推送失败"


def log_banner(mode: str, total: int) -> None:
    print("🚀 快手奖励任务")
    print("═" * 62)
    print(f"运行模式  {mode}")
    print(f"账号数量  {total}")
    print(f"开始时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 62)


def timeline(message: str, branch: str = "◆") -> None:
    print(f"{datetime.now().strftime('%H:%M:%S')}  {branch} {message}")


def log_task_summary(
    total: int, failed: int, notification: str, started: float, mode: str,
    queries: dict[str, int], footer: str, status_override: str | None = None,
) -> None:
    elapsed = round(time.monotonic() - started, 1)
    status = status_override or ("dry_run" if mode == "dry-run" and not failed else ("success" if not failed else "partial_failure"))
    label = "配置失败" if status == "configuration_error" else ("预演通过" if status == "dry_run" else ("全部成功" if status == "success" else "部分失败"))
    payload = {
        "status": status, "mode": mode, "accounts_total": total,
        "accounts_success": total - failed, "accounts_failed": failed,
        "elapsed_seconds": elapsed, "notification": notification,
        "accountStatistics": {"total": total, "passed": queries["success"], "skipped": total - queries["success"] - failed,
                              "failed": failed},
        "taskStatistics": {"total": sum(queries.values()), **queries},
        "task_details": {"奖励状态查询": queries},
    }
    timeline("生成任务总结")
    timeline(f"通知状态：{notification}", "└─")
    print("\n" + "═" * 24 + " 任务统计 " + "═" * 24)
    print(f"最终状态  {label}")
    print(f"账号统计  总数 {total} │ 成功 {total - failed} │ 失败 {failed}")
    print(
        f"任务统计  总数 {total} │ 成功 {queries['success']} │ 已完成 {queries['already_complete']}"
        f" │ 跳过 {queries['skipped']} │ 失败 {queries['failed']}"
    )
    print(f"通知状态  {notification}")
    print(f"总耗时    {elapsed:.1f} 秒")
    print(f"完成时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("═" * 62)
    print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)


def accounts() -> list[str]:
    return list(dict.fromkeys(line.strip() for line in os.environ.get("KUAISHOU_COOKIE", "").splitlines() if line.strip()))


def validate_cookie(cookie: str) -> None:
    if "kuaishou.api_st=" not in cookie:
        raise ValueError("Cookie 缺少 kuaishou.api_st")


def visible_status(value: object) -> dict[str, object]:
    result: dict[str, object] = {}

    def visit(node: object) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if key in VISIBLE_KEYS and isinstance(item, (str, int, float, bool, type(None))):
                    result.setdefault(key, item)
                elif isinstance(item, (dict, list)):
                    visit(item)
        elif isinstance(node, list):
            for item in node[:20]:
                visit(item)

    visit(value)
    return result


def format_reward_status(status: dict[str, object]) -> str:
    detail = []
    state_labels = {
        "signed": "签到标记", "signStatus": "签到状态", "taskStatus": "任务状态",
    }
    known_states = {
        "true": "是", "false": "否", "signed": "已签到", "unsigned": "未签到",
        "completed": "已完成", "pending": "待处理", "success": "成功", "failed": "失败",
        "已签到": "已签到", "未签到": "未签到", "已完成": "已完成", "未完成": "未完成",
        "进行中": "进行中", "待领取": "待领取", "已领取": "已领取",
        "成功": "成功", "失败": "失败",
    }
    for key, label in state_labels.items():
        value = status.get(key)
        if key == "signed" and type(value) is bool:
            state = "已签到" if value else "未签到"
        else:
            text = str(value).strip().lower()
            state = known_states.get(text)
            if state is None and re.fullmatch(r"-?[0-9]{1,3}", text):
                state = f"状态码 {text}"
        if state is not None:
            detail.append(f"{label} {state}")

    metric_labels = {
        "todayCoin": "今日金币", "totalCoin": "累计金币", "totalCash": "累计现金",
        "cash": "现金", "coin": "金币", "coins": "金币数", "balance": "余额",
    }
    for key, label in metric_labels.items():
        text = str(status.get(key)).strip()
        if re.fullmatch(r"-?[0-9]{1,16}(?:\.[0-9]{1,8})?", text):
            detail.append(f"{label} {text}")
    return "；".join(detail) or "接口未返回可展示的奖励状态"


class QueryStop(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        return None


def check_protection(value: object) -> None:
    if _ql_text_re.search(r"安全验证|人机验证|验证码|风控|限流|请求过多|请求频繁|操作频繁|captcha|too many requests",
                          str(value or ""), _ql_text_re.I):
        raise QueryStop("服务要求验证或限制后续查询")


def business_error(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    code = payload.get("result", payload.get("code"))
    message = payload.get("error_msg", payload.get("message"))
    if str(code) in {"403", "412", "418", "423", "429", "451", "503"}:
        raise QueryStop("服务返回验证或访问限制")
    check_protection(message)
    if code in (None, 0, 1, 200, "0", "1", "200", "success", "SUCCESS"):
        return None
    return "服务未确认奖励状态查询"


def query(cookie: str) -> dict[str, object]:
    request = urllib.request.Request(
        ENDPOINT,
        data=b"",
        method="POST",
        headers={
            "Cookie": cookie,
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Kwai/12 Qinglong read-only status",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise RuntimeError("响应超过 1 MiB 限制")
    except urllib.error.HTTPError as error:
        if error.code in {403, 412, 418, 423, 429, 451, 503}:
            raise QueryStop(f"服务要求暂停查询（HTTP {error.code}）") from None
        raise RuntimeError(f"服务未返回有效查询结果（HTTP {error.code}）") from None
    text = raw.decode("utf-8", errors="replace")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        check_protection(text)
        raise RuntimeError("服务没有返回预期的 JSON") from None
    error = business_error(payload)
    if error:
        raise RuntimeError(error)
    return visible_status(payload)


def main() -> int:
    started = time.monotonic()
    values = accounts()
    dry_run = enabled(os.environ.get("KUAISHOU_DRY_RUN"))
    mode = "dry-run" if dry_run else "live"
    queries = {"success": 0, "already_complete": 0, "skipped": 0, "failed": 0}
    log_banner("预演" if dry_run else "正式执行", len(values))
    if not values:
        emit("fatal", error="KUAISHOU_COOKIE 未配置；多账号必须每行一个")
        footer, _ = random_text(dry_run=True)
        notification = notify_summary(f"配置失败：KUAISHOU_COOKIE 未配置\n奖励状态查询：未执行\n{footer}", dry_run)
        log_task_summary(0, 0, notification, started, mode, queries, footer, "configuration_error")
        return 2
    failed = 0
    account_details = []
    service_stopped = False
    for index, cookie in enumerate(values, start=1):
        account_started = time.monotonic()
        if service_stopped:
            queries["skipped"] += 1
            detail = "服务要求暂停后续账号查询"
            account_details.append(f"账号 {index:02d} · {detail}")
            timeline(f"⏭️ 账号 {index:02d} · {detail}")
            emit("account", account=index, ok=False, result="service-stopped")
            continue
        account_ok = False
        query_attempted = False
        detail = "参数校验失败，未查询"
        stage = 1
        tick = time.monotonic()
        print()
        timeline(f"账号 {index:02d} · 阶段 1/3 参数校验（{index}/{len(values)}）")
        try:
            validate_cookie(cookie)
            timeline(f"✅ 阶段 1 Cookie 必要字段完整（内容已隐藏） · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
            stage, tick = 2, time.monotonic()
            timeline(f"账号 {index:02d} · 阶段 2/3 查询奖励状态")
            if dry_run:
                detail = "预演检验了参数，未查询"
                timeline(f"⏭️ 阶段 2 预演模式，未发送网络请求 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
                emit("account", account=index, ok=True, result="dry-run-no-network")
            else:
                query_attempted = True
                detail = "奖励状态查询失败"
                status = query(cookie)
                detail = f"查询成功；{format_reward_status(status)}"
                timeline(f"✅ 阶段 2 奖励状态读取成功 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
                emit("account", account=index, ok=True, result="status-read", status=status)
            account_ok = True
        except (ValueError, RuntimeError, urllib.error.URLError, TimeoutError) as error:
            failed += 1
            service_stopped |= isinstance(error, QueryStop)
            safe_detail = str(error) if isinstance(error, (ValueError, RuntimeError)) else "查询未完成"
            if cookie in safe_detail:
                safe_detail = "查询未完成，详情已隐藏"
            timeline(f"❌ 账号 {index:02d} · 阶段 {stage} 查询失败：{safe_detail} · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
            emit("account", account=index, ok=False, error=safe_detail)
        tick = time.monotonic()
        timeline(f"账号 {index:02d} · 阶段 3/3 生成账号结果")
        timeline(f"📊 阶段 3 已记录当前账号状态 · 耗时 {time.monotonic() - tick:.3f} 秒", "└─")
        query_result = ("success" if account_ok else "failed") if query_attempted else "skipped"
        queries[query_result] += 1
        account_details.append(f"账号 {index:02d} · {detail}")
        timeline(f"账号 {index:02d}：{'✓ 成功' if account_ok else '✗ 失败'}")
        timeline(
            f"总任务 1 │ 成功 {int(query_result == 'success')} │ 已完成 0 "
            f"│ 跳过 {int(query_result == 'skipped')} │ 失败 {int(query_result == 'failed')} "
            f"│ 用时 {time.monotonic() - account_started:.1f} 秒", "└─",
        )
    emit("summary", mode=mode, total=len(values), failed=failed)
    body = "\n".join([
        f"模式：{mode}；账号：{len(values)}；成功：{len(values) - failed}；失败：{failed}",
        f"奖励状态查询：成功 {queries['success']}，未查询 {queries['skipped']}，失败 {queries['failed']}",
        *account_details,
    ])
    footer, _ = random_text(dry_run=dry_run or service_stopped, timeout=3.0)
    notification = notify_summary(f"{body}\n{footer}", dry_run)
    log_task_summary(len(values), failed, notification, started, mode, queries, footer)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
