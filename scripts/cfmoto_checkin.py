#!/usr/bin/env python3
# name: 春风动力签到
# cron: 5 0 * * *
# qinglong-notification-tasks: 签到,发帖,评论,点赞,分享
"""CFMOTO daily points tasks for Qinglong.

cron: 5 0 * * *
new Env('春风动力签到')

Environment:
  CFMOTO_COOKIE             Required. A ticket value or full Cookie header.
                            Separate accounts with newlines.
  CFMOTO_DRY_RUN            Optional. 1 prepares requests without sending them.
  CFMOTO_RANDOM_DELAY_MAX   Optional. Maximum pre-run delay in seconds; default 0.
  CFMOTO_ACTIVITY_COUNT     Optional. Post/comment/like/share rounds; 0-3, default 3.
  CFMOTO_ACTION_DELAY      Optional. Delay between actions; 0-30 seconds, default 2.
  CFMOTO_POST_CONTENTS     Optional. Post texts separated by newlines or |.
  CFMOTO_NOTIFY             Optional. 0 disables notify.py integration.
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import fnmatch as _ql_notify_fnmatch
import os as _ql_notify_os
import re as _ql_notify_re
_ql_notify_raw = _ql_notify_os.environ.get("QINGLONG_NOTIFY")
if _ql_notify_raw is None or str(_ql_notify_raw).strip().lower() in {"", "auto"}:
    _ql_notify_selection = _ql_notify_os.environ.get("QINGLONG_NOTIFY_SCRIPTS")
    if _ql_notify_selection is None:
        _ql_notify_enabled = True
    else:
        _ql_notify_selectors = [item.lower() for item in _ql_notify_re.split(r"[,;\s]+", _ql_notify_selection.strip()) if item]
        _ql_notify_identities = ('0ba7bb41fd4c339c', 'scripts/cfmoto_checkin.py', 'cfmoto_checkin.py', 'cfmoto_checkin')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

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


import builtins
import json
import importlib.util
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any


NAME = "春风动力签到"
SIGN_URL = "https://c.cfmoto.com/cfmotoservermall/app/integral/task/complete/v1"
PUBLISH_URL = "https://c.cfmoto.com/jv/bbs/post/create-v5/"
COMMENT_URL = "https://c.cfmoto.com/jv/bbs/article/comment-v1/"
LIKE_URL = "https://c.cfmoto.com/jv/bbs/post/thumbs_up/{post_id}"
MAX_DAILY_ACTIVITIES = 3
TASK_NAMES = ("签到", "发帖", "评论", "点赞", "分享")
OUTCOME_LABELS = {"success": "成功", "already_complete": "已完成", "skipped": "跳过", "failed": "失败"}
OUTCOME_ICONS = {"success": "✓", "already_complete": "☑", "skipped": "↳", "failed": "✗"}
DEFAULT_USER_AGENT = (
    "MOBILE|iOS|15.4|KLICEN_APP|5.0.1|iPhone|iPhone|1170*2532|"
    "13C74FB1-4F8C-42FD-BCB7-836DB6AF2FB3"
)
SUCCESS_HINTS = ("成功", "完成")
ALREADY_DONE_HINTS = ("已签到", "重复签到", "已完成", "今日已签", "次数已达上限", "已达上限")
DEFAULT_CONTENTS = (
    "保持热爱，奔赴山海。",
    "一路向前，沿途都是风景。",
    "骑行不止，热爱不息。",
    "今天也是元气满满的一天。",
    "心中有方向，脚下有力量。",
    "享受旅程，也享受抵达。",
)


@dataclass(frozen=True)
class Result:
    ok: bool
    message: str
    points: int | float | None = None
    already_done: bool = False
    task_name: str = ""
    skipped: bool = False
    service_stopped: bool = False

    @property
    def outcome(self) -> str:
        if self.skipped:
            return "skipped"
        if self.already_done:
            return "already_complete"
        return "success" if self.ok else "failed"


def enabled(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_accounts(value: str) -> list[str]:
    """Return unique non-empty accounts while preserving their order."""
    accounts: list[str] = []
    seen: set[str] = set()
    for line in str(value or "").splitlines():
        account = line.strip()
        if account and account not in seen:
            accounts.append(account)
            seen.add(account)
    return accounts


def ticket_from_account(account: str) -> str:
    """Accept either a bare ticket or a full Cookie header."""
    value = account.strip()
    match = re.search(r"(?:^|;\s*)ticket=([^;]+)", value, flags=re.IGNORECASE)
    if match:
        return match.group(1).strip()
    if ";" in value or re.match(r"^[A-Za-z_][A-Za-z0-9_-]*=", value):
        raise ValueError("完整 Cookie 中没有 ticket 字段")
    if not value:
        raise ValueError("ticket 为空")
    return value


def parse_response(payload: Any, action: str) -> Result:
    if not isinstance(payload, dict):
        return Result(False, "接口响应格式异常")
    code = payload.get("code")
    message = str(payload.get("msg") or payload.get("message") or "").strip()
    data = payload.get("data")
    points = data if isinstance(data, (int, float)) and not isinstance(data, bool) else None

    if str(code) == "0":
        detail = f"{action}成功，获得 {points:g} 积分" if points and points > 0 else f"{action}成功"
        return Result(True, detail, points=points)
    if any(hint in message for hint in ALREADY_DONE_HINTS):
        return Result(True, f"{action}今日已完成", already_done=True)
    if code is None and any(hint in message for hint in SUCCESS_HINTS):
        return Result(True, f"{action}成功")
    safe_code = str(code) if re.fullmatch(r"[A-Za-z0-9_-]{1,20}", str(code)) else "未知"
    return Result(False, f"{action}未获成功回执（业务码 {safe_code}）")


class ServiceStop(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, new_url):
        return None


def check_protection(value: object) -> None:
    if re.search(r"安全验证|人机验证|验证码|风控|限流|请求过多|请求频繁|操作频繁|captcha|too many requests",
                 str(value or ""), re.I):
        raise ServiceStop("服务要求验证或限制操作，已停止后续业务请求")


def request_json(
    url: str, ticket: str, method: str, payload: dict[str, Any], timeout: float = 15.0
) -> tuple[dict[str, Any] | None, str | None]:
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Cookie": f"ticket={ticket}",
            "User-Agent": os.getenv("CFMOTO_USER_AGENT", DEFAULT_USER_AGENT),
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                return None, "接口响应超过 1 MiB，已拒绝处理"
            charset = response.headers.get_content_charset() or "utf-8"
            text = raw.decode(charset, errors="replace")
            try:
                payload = json.loads(text)
            except json.JSONDecodeError:
                check_protection(text)
                raise
            if not isinstance(payload, dict):
                return None, "接口响应格式异常"
            if str(payload.get("code")) in {"403", "412", "418", "423", "429", "451", "503"}:
                raise ServiceStop("服务业务回执要求验证或限制操作")
            check_protection(payload.get("msg") or payload.get("message"))
            return payload, None
    except urllib.error.HTTPError as error:
        if error.code in {403, 412, 418, 423, 429, 451, 503}:
            raise ServiceStop(f"服务要求验证或限制操作（HTTP {error.code}）") from None
        return None, f"HTTP {error.code}"
    except urllib.error.URLError as error:
        reason = getattr(error, "reason", None)
        return None, "网络请求失败" + (f"（{type(reason).__name__}）" if reason else "")
    except TimeoutError:
        return None, "网络请求超时"
    except (UnicodeError, json.JSONDecodeError):
        return None, "接口未返回有效 JSON"


def request_task(ticket: str, task_detail: int, action: str) -> Result:
    payload, error = request_json(
        SIGN_URL, ticket, "PUT", {"completeStatu": 1, "taskDetail": task_detail}
    )
    return Result(False, f"{action}失败：{error}") if error else parse_response(payload, action)


def publish(ticket: str, content: str) -> tuple[Result, str | None]:
    payload, error = request_json(
        PUBLISH_URL,
        ticket,
        "POST",
        {
            "title": "",
            "content": content,
            "media_type": "TEXT",
            "is_vote": False,
            "address": "",
            "city_code": "0",
            "latitude": 0.0,
            "longitude": 0.0,
            "resource_list": [],
            "topic_list": [],
            "post_vote_list": [],
        },
    )
    if error:
        return Result(False, f"发帖失败：{error}"), None
    result = parse_response(payload, "发帖")
    data = payload.get("data") if payload else None
    post_id = data.get("id") if isinstance(data, dict) else None
    if result.ok and not result.already_done and not post_id:
        return Result(False, "发帖失败：响应缺少帖子 ID"), None
    return result, str(post_id) if post_id else None


def comment(ticket: str, post_id: str, content: str) -> Result:
    payload, error = request_json(
        COMMENT_URL, ticket, "POST", {"post_id": post_id, "content": content}
    )
    return Result(False, f"评论失败：{error}") if error else parse_response(payload, "评论")


def like(ticket: str, post_id: str) -> Result:
    payload, error = request_json(
        LIKE_URL.format(post_id=post_id), ticket, "POST", {"post_id": post_id}
    )
    return Result(False, f"点赞失败：{error}") if error else parse_response(payload, "点赞")


def notify(summary: str, dry_run: bool = False) -> str:
    if not enabled("QINGLONG_NOTIFY", default=True) or not enabled("CFMOTO_NOTIFY", default=True):
        return "⏭️ 已关闭"
    if dry_run:
        return "⏭️ 预演不推送"
    system_notify = getattr(getattr(builtins, "QLAPI", None), "systemNotify", None)
    if callable(system_notify):
        try:
            result = system_notify({"title": NAME, "content": summary})
            if isinstance(result, dict) and result.get("code") == 200:
                return "✅ 青龙任务总结已推送"
        except Exception:
            pass
        print(f"[{NAME}] 青龙面板通知失败，请检查面板通知配置。", file=sys.stderr)
        return "⚠️ 推送失败"
    sender = None
    try:
        from notify import send as sender  # type: ignore
    except Exception:
        search_roots = [
            os.getenv("QINGLONG_NOTIFY_DIR", ""),
            "/ql/data/scripts",
            "/ql/scripts",
            str(Path.cwd()),
        ]
        for root in filter(None, search_roots):
            notify_path = Path(root) / "notify.py"
            if not notify_path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("qinglong_notify", notify_path)
            if spec and spec.loader:
                try:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    sender = getattr(module, "send", None)
                    if callable(sender):
                        break
                except Exception:
                    continue
    if not callable(sender):
        print(f"[{NAME}] 未找到青龙 notify.py，已跳过任务总结推送。", file=sys.stderr)
        return "⚠️ 未找到通知组件"
    try:
        sender(NAME, summary)
        return "ℹ️ 已调用青龙通知组件"
    except Exception as error:  # Notifications must not change the task result.
        print(f"[{NAME}] 通知发送失败：{type(error).__name__}", file=sys.stderr)
        return "⚠️ 推送失败"


def log_banner(mode: str, total: int) -> None:
    timeline(f"==== {NAME} 开始 ====")
    timeline(f"🕐 开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    timeline(f"🎯 运行模式：{'断网预演' if mode == '预演' else mode}")
    timeline(f"📝 账号数量：{total}")


def timeline(message: str, branch: str = "◆") -> None:
    indent = "  " if branch in {"├─", "└─"} else ""
    print(f"[{datetime.now():%H:%M:%S}] {indent}{message}")


def task_counts(results: list[Result]) -> dict[str, int]:
    counts = dict.fromkeys(OUTCOME_LABELS, 0)
    for result in results:
        counts[result.outcome] += 1
    return counts


def format_task_counts(counts: dict[str, int]) -> str:
    return " │ ".join(f"{label} {counts[outcome]}" for outcome, label in OUTCOME_LABELS.items())


def show_task_counts(counts: dict[str, int]) -> None:
    for key, label in (("success", "✅ 成功"), ("already_complete", "☑️ 已完成"),
                       ("skipped", "⏭️ 跳过"), ("failed", "❌ 失败")):
        timeline(f"{label}：{counts[key]}")


def log_task_summary(account_results: list[list[Result]], started: float, dry_run: bool,
                     configuration_error: str | None = None) -> int:
    accounts = len(account_results)
    account_failed = sum(any(result.outcome == "failed" for result in items) for items in account_results)
    results = [result for items in account_results for result in items]
    counts = task_counts(results)
    per_task = {name: task_counts([result for result in results if result.task_name == name]) for name in TASK_NAMES}
    status = "configuration_error" if configuration_error else ("dry_run" if dry_run and not account_failed else ("success" if not account_failed else "partial_failure"))
    label = "配置失败" if status == "configuration_error" else ("预演通过" if status == "dry_run" else ("执行完成" if status == "success" else "部分成功"))
    account_line = f"账号统计  总数 {accounts} │ 无失败 {accounts - account_failed} │ 有失败 {account_failed}"
    task_line = f"任务统计  总数 {len(results)} │ {format_task_counts(counts)}"
    task_lines = [f"{name}  {format_task_counts(per_task[name])}" for name in TASK_NAMES]
    summary_lines = [f"最终状态  {label}"]
    if configuration_error:
        summary_lines.append(configuration_error)
    body = "\n".join([*summary_lines, account_line, task_line, *task_lines])
    footer, _ = random_text(dry_run=dry_run or bool(configuration_error)
                            or any(item.service_stopped for item in results), timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry_run=dry_run)
    elapsed = round(time.monotonic() - started, 1)
    payload = {"status": status, "mode": "dry-run" if dry_run else "live", "accounts_total": accounts,
               "accounts_success": accounts - account_failed, "accounts_partial_or_failed": account_failed,
               "tasks_total": len(results), "tasks_success": counts["success"],
               "tasks_already_complete": counts["already_complete"], "tasks_skipped": counts["skipped"],
               "tasks_failed": counts["failed"], "task_details": per_task, "elapsed_seconds": elapsed,
               "accountStatistics": {
                   "total": accounts, "passed": sum(any(row.outcome in ("success", "already_complete") for row in rows)
                                                     and not any(row.outcome == "failed" for row in rows)
                                                     for rows in account_results),
                   "skipped": sum(all(row.outcome == "skipped" for row in rows) for rows in account_results),
                   "failed": account_failed},
               "taskStatistics": {"total": len(results), **counts}, "notification": notification}
    timeline("=" * 60)
    timeline("📊 === 汇总统计 ===")
    timeline(f"📋 任务统计 · 总数：{len(results)}")
    show_task_counts(counts)
    for task_line in task_lines:
        timeline(task_line)
    timeline(f"👥 账号统计 · 总数：{accounts}")
    timeline(f"账号汇总：无失败 {accounts - account_failed} 个，存在失败 {account_failed} 个")
    timeline(f"📢 通知状态：{notification}")
    timeline(f"⏱️ 总耗时：{elapsed:.1f} 秒")
    timeline(f"🕐 完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    timeline(f"🎉 最终状态：{'断网预演' if status == 'dry_run' else label}")
    timeline(f"==== {NAME} 完成 ====")
    print("TASK_SUMMARY=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return account_failed


def configured_delay() -> int:
    raw = os.getenv("CFMOTO_RANDOM_DELAY_MAX", "0").strip()
    try:
        maximum = int(raw)
    except ValueError as error:
        raise ValueError("CFMOTO_RANDOM_DELAY_MAX 必须是整数") from error
    if not 0 <= maximum <= 3600:
        raise ValueError("CFMOTO_RANDOM_DELAY_MAX 必须在 0 到 3600 之间")
    return random.randint(0, maximum) if maximum else 0


def bounded_number(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as error:
        raise ValueError(f"{name} 必须是整数") from error
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须在 {minimum} 到 {maximum} 之间")
    return value


def post_contents() -> list[str]:
    configured = os.getenv("CFMOTO_POST_CONTENTS", "")
    return [item for item in re.split(r"[|\r\n]+", configured) if item.strip()]


def activity_content(fallbacks: list[str], action: str, account_index: int) -> str:
    text, error = random_text(fallbacks)
    if error:
        timeline(f"账号 {account_index:02d}：! 文案接口不可用（{error}）", "├─")
        timeline(f"账号 {account_index:02d}：已切换本地兜底文案", "↳")
    else:
        timeline(f"账号 {account_index:02d}：✓ {action}使用接口随机文案", "├─")
    return text


def show(index: int, result: Result) -> None:
    icon = OUTCOME_ICONS[result.outcome]
    timeline(f"账号 {index:02d}：{icon} {result.message}", "└─")


def account_phase(index: int, number: int, name: str) -> float:
    timeline(f"🎯 [{number}/4] {name}")
    return time.monotonic()


def phase_finished(index: int, number: int, started: float, detail: str) -> None:
    timeline(f"[{number}/4] {detail} · 耗时 {time.monotonic() - started:.3f} 秒", "└─")


def run_account(ticket: str, index: int, activity_count: int, action_delay: int) -> list[Result]:
    stage = account_phase(index, 1, "参数校验")
    phase_finished(index, 1, stage, "✅ 票据格式已核验")
    results: list[Result] = []
    active_task = "签到"
    try:
        stage = account_phase(index, 2, "每日签到")
        results.append(replace(request_task(ticket, 8, "签到"), task_name="签到"))
        show(index, results[-1])
        phase_finished(index, 2, stage, OUTCOME_LABELS[results[-1].outcome])
        contents = post_contents()
        stage = account_phase(index, 3, "社区互动")

        def body_for(action: str) -> str:
            if contents:
                timeline(f"账号 {index:02d}：{action}使用显式配置的原文", "├─")
                return random.choice(contents)
            return activity_content(list(DEFAULT_CONTENTS), action, index)

        timeline(f"账号 {index:02d}：计划执行 {activity_count} 轮发帖、评论、点赞和分享", "└─")

        if not activity_count:
            for task_name in TASK_NAMES[1:]:
                result = Result(False, f"{task_name}未启用，已跳过", task_name=task_name, skipped=True)
                results.append(result)
                show(index, result)

        for round_index in range(activity_count):
            timeline(f"账号 {index:02d}：第 {round_index + 1}/{activity_count} 轮社区互动")
            if action_delay:
                time.sleep(action_delay)
            content = body_for("发帖")
            active_task = "发帖"
            publish_result, post_id = publish(ticket, content)
            results.append(replace(publish_result, task_name="发帖"))
            show(index, publish_result)

            if post_id:
                if action_delay:
                    time.sleep(action_delay)
                comment_content = body_for("评论")
                active_task = "评论"
                comment_result = comment(ticket, post_id, comment_content)
                results.append(replace(comment_result, task_name="评论"))
                show(index, comment_result)

                if action_delay:
                    time.sleep(action_delay)
                active_task = "点赞"
                like_result = like(ticket, post_id)
                results.append(replace(like_result, task_name="点赞"))
                show(index, like_result)
            else:
                for task_name in ("评论", "点赞"):
                    result = Result(False, f"缺少帖子 ID，已跳过{task_name}", task_name=task_name, skipped=True)
                    results.append(result)
                    show(index, result)

            if action_delay:
                time.sleep(action_delay)
            active_task = "分享"
            share_result = request_task(ticket, 13, "分享")
            results.append(replace(share_result, task_name="分享"))
            show(index, share_result)

        phase_finished(index, 3, stage, format_task_counts(task_counts(results[1:])))
        stage = account_phase(index, 4, "生成账号结果")
        phase_finished(index, 4, stage, "全部动作已记录")
    except ServiceStop as error:
        failed = Result(False, str(error), task_name=active_task, service_stopped=True)
        results.append(failed)
        show(index, failed)
        phase_finished(index, 2 if active_task == "签到" else 3, stage, "服务限制后续请求")
        planned = ("签到",) + TASK_NAMES[1:] * max(1, activity_count)
        results.extend(Result(False, "服务限制后续请求", task_name=task, skipped=True)
                       for task in planned[len(results):])
    return results


def main() -> int:
    started = time.monotonic()
    dry_run = enabled("CFMOTO_DRY_RUN")
    accounts = parse_accounts(os.getenv("CFMOTO_COOKIE", ""))
    if not accounts:
        log_banner("预演" if dry_run else "正式执行", 0)
        message = "配置失败：缺少 CFMOTO_COOKIE。请填写 ticket 值或包含 ticket 的完整 Cookie。"
        print(f"[{NAME}] {message}", file=sys.stderr)
        log_task_summary([], started, dry_run, configuration_error=message)
        return 2

    try:
        tickets = list(dict.fromkeys(ticket_from_account(account) for account in accounts))
        delay = configured_delay()
        activity_count = bounded_number(
            "CFMOTO_ACTIVITY_COUNT", MAX_DAILY_ACTIVITIES, 0, MAX_DAILY_ACTIVITIES
        )
        action_delay = bounded_number("CFMOTO_ACTION_DELAY", 2, 0, 30)
    except ValueError as error:
        log_banner("预演" if dry_run else "正式执行", len(accounts))
        message = f"配置错误：{error}"
        print(f"[{NAME}] {message}", file=sys.stderr)
        log_task_summary([], started, dry_run, configuration_error=message)
        return 2

    log_banner("预演" if dry_run else "正式执行", len(tickets))
    timeline(f"互动任务：{activity_count}/{MAX_DAILY_ACTIVITIES} 轮", "└─")
    if delay and not dry_run:
        timeline(f"随机延迟 {delay} 秒", "└─")
        time.sleep(delay)

    account_results: list[list[Result]] = []
    service_stopped = False
    for index, ticket in enumerate(tickets, 1):
        account_started = time.monotonic()
        print()
        timeline(f"==== 账号 {index}/{len(tickets)} 开始 ====")
        if dry_run:
            planned = 1 + activity_count * 4
            for number, (name, detail) in enumerate((
                ("参数校验", "票据格式已核验"),
                ("每日签到", "预演未发送请求"),
                ("社区互动", f"计划 {planned - 1} 个互动请求，未发送"),
                ("生成账号结果", f"预演完成，计划 {planned} 个请求，未发送任何请求"),
            ), 1):
                stage = account_phase(index, number, name)
                phase_finished(index, number, stage, detail)
            task_names = ("签到",) + TASK_NAMES[1:] * max(1, activity_count)
            results = [Result(False, "预演未发送请求", task_name=name, skipped=True) for name in task_names]
        elif service_stopped:
            planned = ("签到",) + TASK_NAMES[1:] * max(1, activity_count)
            results = [Result(False, "服务限制后续请求", task_name=name, skipped=True) for name in planned]
            timeline(f"⏭️ 账号 {index:02d} 跳过：服务要求暂停后续请求", "└─")
        else:
            results = run_account(ticket, index, activity_count, action_delay)
            service_stopped = any(item.service_stopped for item in results)
        account_results.append(results)
        counts = task_counts(results)
        if dry_run:
            account_label = "↳ 预演"
        elif counts["skipped"] == len(results):
            account_label = "⏭️ 已跳过"
        elif counts["failed"]:
            account_label = "! 部分成功" if counts["success"] or counts["already_complete"] else "✗ 失败"
        else:
            account_label = "✓ 无失败"
        timeline(f"📊 === 账号 {index}/{len(tickets)} 任务统计 ===")
        timeline(f"📋 总数：{len(results)}")
        show_task_counts(counts)
        timeline(f"{account_label} · 用时 {time.monotonic() - account_started:.1f} 秒")
        timeline(f"==== 账号 {index}/{len(tickets)} 完成 ====")
        timeline(f"📊 账号进度：{index}/{len(tickets)} ({index / len(tickets):.1%})")

    failed_accounts = log_task_summary(account_results, started, dry_run)
    return 0 if failed_accounts == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
