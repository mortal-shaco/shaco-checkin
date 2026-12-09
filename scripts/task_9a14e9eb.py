#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: MT论坛签到
# cron: 39 0 * * *
"""
MT论坛自动签到（维护版）

上游来源: https://github.com/gaohan-cmd/mt (main.py)
原始作者与许可证: Apache-2.0 — Copyright 保留自上游仓库

功能:
  - 使用账号密码登录 MT 论坛 (bbs.binmt.cc)
  - 执行每日签到 (k_misign)

环境变量:
  MTLUNTAN          必填。每行一个账号，格式: 用户名&密码（仅按第一个 & 分割）
  mtluntan          可选兼容别名（当 MTLUNTAN 未设置时生效）
  MTLUNTAN_DRY_RUN  设为 1/true/yes/on 时启用断网预演
  QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS  通知开关（见青龙通知策略）

定时: 0 0 * * *
"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import json
import os
import re
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPCookieProcessor
from http.cookiejar import CookieJar

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
SCRIPT_NAME = "MT论坛签到"
CATALOG_ID = "9a14e9eb7997f1a3"
SCRIPT_FILENAME = "candidate.py"
BASE_URL = "https://bbs.binmt.cc"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/96.0.4664.45 Safari/537.36"
)
HTTP_TIMEOUT = 20
DRY_RUN_ENV = "MTLUNTAN_DRY_RUN"
CRED_ENV = "MTLUNTAN"
CRED_ENV_ALIAS = "mtluntan"

ICON_OK = "✅"
ICON_DONE = "☑️"
ICON_SKIP = "⏭️"
ICON_WARN = "⚠️"
ICON_FAIL = "❌"


# ---------------------------------------------------------------------------
# 时间 / 日志
# ---------------------------------------------------------------------------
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


def _now() -> datetime:
    return datetime.now()


def _ts(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).strftime("%H:%M:%S")


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _now()).strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    print(f"[{_ts()}] {msg}", flush=True)


def log_stage(index: int, title: str, detail: str = "", total: int = 2) -> None:
    suffix = f" · {detail}" if detail else ""
    icon = ICON_SKIP if detail == "跳过真实网络请求" else "📌"
    log(f"{icon} [{index}/{total}] {title}{suffix}")


def log_counts(success, done, skipped, failed):
    log(f"{ICON_OK} 成功：{success}")
    log(f"{ICON_DONE} 已完成：{done}")
    log(f"{ICON_SKIP} 跳过：{skipped}")
    log(f"{ICON_FAIL} 失败：{failed}")


def log_account_end(index, total, identity, stats, elapsed_ms, *, dry=False):
    log(f"📊 === 账号 {index}/{total} 任务统计 ===")
    log(f"📋 总数：{stats['total']}")
    log_counts(0 if dry else stats["success"], stats["alreadyComplete"], stats["skipped"], stats["failed"])
    if dry:
        log(f"📝 参数检查通过：{stats['success']}")
    log(f"👤 账号信息：{identity} · 耗时 {elapsed_ms / 1000:.3f} 秒")
    log(f"==== 账号 {index}/{total} 完成 ====")
    log(f"📊 账号进度：{index}/{total} ({index / total:.1%})")


def log_final_totals(results, dry, success, done, skipped, failed):
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(f"📋 任务统计 · 总数：{success + done + skipped + failed}")
    log_counts(0 if dry else success, done, skipped, failed)
    if dry:
        log(f"📝 参数检查通过：{success}")
    log(f"👥 账号统计 · 总数：{len(results)}")
    account_skips = sum(row.get("status") == "skipped" for row in results)
    account_failures = sum(not row.get("ok") and row.get("status") != "skipped" for row in results)
    passed = sum(bool(row.get("ok")) for row in results)
    log_counts(0 if dry else passed, 0, account_skips, account_failures)
    if dry:
        log(f"📝 预演通过：{passed}")


def log_final_state(status):
    label = {"success": "成功", "failure": "失败", "partial-failure": "部分失败",
             "configuration-error": "配置错误", "dry-run": "断网预演"}[status]
    log(f"🎉 最终状态：{label}")
    log(f"==== {SCRIPT_NAME} 完成 ====")


# ---------------------------------------------------------------------------
# 环境 / 账号解析
# ---------------------------------------------------------------------------
def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _is_dry_run() -> bool:
    return _env_truthy(DRY_RUN_ENV)


def _read_credential_raw() -> Tuple[str, str]:
    primary = os.getenv(CRED_ENV)
    if primary is not None and primary.strip() != "":
        return primary, CRED_ENV
    alias = os.getenv(CRED_ENV_ALIAS)
    if alias is not None and alias.strip() != "":
        return alias, CRED_ENV_ALIAS
    return "", ""


def parse_accounts(raw: str) -> List[Dict[str, str]]:
    """每行一个账号；仅按第一个 & 分割用户名与密码。"""
    accounts: List[Dict[str, str]] = []
    seen = set()
    for line_no, line in enumerate(raw.splitlines(), start=1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if "&" not in text:
            raise ValueError(
                f"第 {line_no} 行账号格式无效：缺少用户名与密码分隔符 &"
            )
        username, password = text.split("&", 1)
        username = username.strip()
        password = password.strip()
        if not username or not password:
            raise ValueError(
                f"第 {line_no} 行账号格式无效：用户名或密码为空"
            )
        identity = (username, password)
        if identity in seen:
            continue
        seen.add(identity)
        accounts.append({"username": username, "password": password})
    return accounts


# ---------------------------------------------------------------------------
# 通知（青龙 notify.py / sendNotify）
# ---------------------------------------------------------------------------
def _notify_global_mode() -> str:
    raw = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if raw in {"", "auto"}:
        return "auto"
    if raw in {"1", "true", "yes", "on"}:
        return "enabled"
    if raw in {"0", "false", "no", "off"}:
        return "disabled"
    return "auto"


def _script_selectors() -> Optional[List[str]]:
    raw = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if raw is None:
        return None
    if raw.strip() == "":
        return []
    parts = re.split(r"[\s,;]+", raw.strip())
    return [p for p in parts if p]


def _selector_match(selector: str) -> bool:
    sel = selector.strip()
    if not sel:
        return False
    if sel == "*":
        return True
    candidates = {
        CATALOG_ID,
        SCRIPT_FILENAME,
        f"scripts/{SCRIPT_FILENAME}",
        SCRIPT_NAME,
    }
    if sel in candidates:
        return True
    if sel.endswith("*") and SCRIPT_FILENAME.startswith(sel[:-1]):
        return True
    return False


def _should_notify() -> bool:
    mode = _notify_global_mode()
    if mode == "disabled":
        return False
    selectors = _script_selectors()
    if selectors is None:
        # listed-only 默认：未设置脚本列表时发送
        return True
    if not selectors:
        return False
    return any(_selector_match(s) for s in selectors)


def _load_notify_send():
    try:
        from notify import send as notify_send  # type: ignore

        return notify_send
    except Exception:
        pass
    search_dirs = []
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    if custom:
        search_dirs.append(custom)
    search_dirs.extend(["/ql/data/scripts", "/ql/scripts"])
    for directory in search_dirs:
        path = os.path.join(directory, "notify.py")
        if not os.path.isfile(path):
            continue
        try:
            import importlib.util

            spec = importlib.util.spec_from_file_location("ql_notify", path)
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            send = getattr(mod, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def send_notification(title: str, body: str) -> str:
    """发送脱敏通知；失败仅记录，不影响业务退出码。"""
    if not _should_notify():
        log("通知: 已跳过（全局开关或脚本选择未启用）")
        return "skipped"
    sender = _load_notify_send()
    if sender is None:
        log(f"{ICON_WARN} 通知: 未找到 notify.py，已跳过发送")
        return "unavailable"
    try:
        sender(title, body)
        log(f"{ICON_OK} 通知: 已发送")
        return "sent"
    except Exception as exc:
        log(f"{ICON_WARN} 通知发送失败: {type(exc).__name__}")
        return "failed"


# ---------------------------------------------------------------------------
# HTTP（标准库，无第三方依赖）
# ---------------------------------------------------------------------------
class ForumClient:
    def __init__(self, timeout: int = HTTP_TIMEOUT) -> None:
        self.timeout = timeout
        self.cj = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cj))

    def request(
        self,
        url: str,
        method: str = "GET",
        data: Optional[Dict[str, str]] = None,
    ) -> str:
        body = None
        headers = {
            "User-Agent": UA,
            "Referer": f"{BASE_URL}/forum.php",
        }
        if data is not None:
            from urllib.parse import urlencode

            body = urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = Request(url, data=body, headers=headers, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read()
                charset = resp.headers.get_content_charset() or "utf-8"
                return raw.decode(charset, errors="replace")
        except HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code}: {url}") from exc
        except URLError as exc:
            raise RuntimeError(f"网络错误: {exc.reason}") from exc
        except Exception as exc:
            raise RuntimeError(f"请求失败: {type(exc).__name__}: {exc}") from exc


def _extract_loginhash(html: str) -> str:
    m = re.search(r"loginhash=([^\"'&>]+)", html)
    if not m:
        raise RuntimeError("未能从登录页解析 loginhash")
    return m.group(1)


def _extract_formhash(html: str) -> str:
    m = re.search(r'name="formhash"\s+value="([^"]+)"', html)
    if not m:
        m = re.search(r'formhash"\s+value="([^"]+)"', html)
    if not m:
        raise RuntimeError("未能解析 formhash")
    return m.group(1)


def _parse_login_identity(login_html: str) -> str:
    m = re.search(r"欢迎您回来，(.*?)，现在", login_html)
    if not m:
        return ""
    return m.group(1).strip()


def _parse_sign_root(xml_text: str) -> str:
    m = re.search(r"<root><([\s\S]*?)</root>", xml_text)
    if m:
        return m.group(1).strip()
    # 兼容直接返回文本
    text = xml_text.strip()
    if text:
        return text[:200]
    return ""


def login_and_sign(username: str, password: str) -> Dict[str, Any]:
    """登录并签到。成功时返回 identity / sign_message。"""
    client = ForumClient()
    login_page_url = (
        f"{BASE_URL}/member.php?mod=logging&action=login"
        "&infloat=yes&handlekey=login&inajax=1&ajaxtarget=fwin_content_login"
    )
    page = client.request(login_page_url)
    loginhash = _extract_loginhash(page)
    formhash = _extract_formhash(page)
    denurl = (
        f"{BASE_URL}/member.php?mod=logging&action=login&loginsubmit=yes"
        f"&handlekey=login&loginhash={loginhash}&inajax=1"
    )
    payload = {
        "formhash": formhash,
        "referer": f"{BASE_URL}/forum.php",
        "loginfield": "username",
        "username": username,
        "password": password,
        "questionid": "0",
        "answer": "",
    }
    login_resp = client.request(denurl, method="POST", data=payload)
    if "欢迎您回来" not in login_resp:
        # 常见失败提示（不打印原始全文）
        if "密码错误" in login_resp or "登录失败" in login_resp:
            raise RuntimeError("登录失败：账号或密码不正确")
        raise RuntimeError("登录失败：未检测到欢迎回来标识")

    identity = _parse_login_identity(login_resp)
    sign_page = client.request(f"{BASE_URL}/k_misign-sign.html")
    sign_formhash = _extract_formhash(sign_page)
    qdurl = (
        f"{BASE_URL}/plugin.php?id=k_misign:sign&operation=qiandao"
        f"&format=text&formhash={sign_formhash}"
    )
    qd_resp = client.request(qdurl)
    sign_msg = _parse_sign_root(qd_resp)
    if not sign_msg:
        raise RuntimeError("签到失败：响应为空")
    if any(m in sign_msg for m in ("需要先登录", "未登录", "请先登录")):
        raise RuntimeError("签到失败：会话无效或未登录")

    already = any(k in sign_msg for k in ("已签", "已经签到", "重复签到"))
    # k_misign 成功常见文案：签到成功 / 已签到 / 奖励积分等非空正文
    explicit_ok = any(
        k in sign_msg for k in ("成功", "签到", "积分", "奖励")
    ) or already
    if not explicit_ok and re.search(r"(?i)error|fail|失败", sign_msg):
        raise RuntimeError(f"签到未成功: {sign_msg[:80]}")

    return {
        "identity": identity,
        "sign_message": sign_msg[:120],
        "already_signed": already,
    }


# ---------------------------------------------------------------------------
# 账号执行
# ---------------------------------------------------------------------------
def run_account_dry(
    index: int, total: int, account: Dict[str, str]
) -> Dict[str, Any]:
    started = _now()
    label = f"账号{index}"
    log(f"==== 账号 {index}/{total} 开始 ====")
    stats = {
        "total": 2,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    result: Dict[str, Any] = {
        "index": index,
        "identity": label,
        "ok": True,
        "status": "success",
        "message": "预演通过",
        "elapsedMs": 0,
    }

    log_stage(1, "校验账号格式", "用户名与密码均已提供")
    stats["success"] += 1
    log(f"  {ICON_OK} 格式有效（不输出凭据）")

    log_stage(2, "预演登录与签到", "跳过真实网络请求")
    stats["skipped"] += 1
    log(f"  {ICON_SKIP} 断网预演：将登录 bbs.binmt.cc 并执行 k_misign 签到")

    elapsed = int((_now() - started).total_seconds() * 1000)
    result["elapsedMs"] = elapsed
    log_account_end(index, total, result["identity"], stats, elapsed, dry=True)
    result["stats"] = stats
    return result


def run_account_live(
    index: int, total: int, account: Dict[str, str]
) -> Dict[str, Any]:
    started = _now()
    label = f"账号{index}"
    log(f"==== 账号 {index}/{total} 开始 ====")
    stats = {
        "total": 2,
        "success": 0,
        "alreadyComplete": 0,
        "skipped": 0,
        "failed": 0,
    }
    result: Dict[str, Any] = {
        "index": index,
        "identity": label,
        "ok": False,
        "status": "failure",
        "message": "",
        "elapsedMs": 0,
        "stats": stats,
    }
    try:
        log_stage(1, "登录 MT 论坛")
        # 登录+签到合并在一次会话中，分步记录
        outcome = login_and_sign(account["username"], account["password"])
        log(f"  {ICON_OK} 登录成功")
        stats["success"] += 1

        log_stage(2, "执行每日签到")
        sign_msg = outcome.get("sign_message") or ""
        if outcome.get("already_signed"):
            stats["alreadyComplete"] += 1
            log(f"  {ICON_DONE} 今日已签到: {sign_msg}")
            result["message"] = f"已签到: {sign_msg}"
        else:
            stats["success"] += 1
            log(f"  {ICON_OK} 签到结果: {sign_msg}")
            result["message"] = f"签到成功: {sign_msg}"
        result["ok"] = True
        result["status"] = "success"
    except Exception as exc:
        stats["failed"] += 1
        result["ok"] = False
        result["status"] = "failure"
        result["message"] = str(exc)[:200]
        log(f"  {ICON_FAIL} {result['message']}")

    elapsed = int((_now() - started).total_seconds() * 1000)
    result["elapsedMs"] = elapsed
    log_account_end(index, total, result["identity"], stats, elapsed)
    return result


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main() -> int:
    task_start = _now()
    dry = _is_dry_run()
    mode = "dry-run" if dry else "live"

    log(f"==== {SCRIPT_NAME} 开始 ====")
    log(f"🕐 开始时间：{_iso(task_start)}")
    log(f"🎯 运行模式：{'断网预演' if dry else '正式执行'}")
    log(f"目录 ID: {CATALOG_ID}")

    notify_status = "pending"
    exit_code = 0
    account_results: List[Dict[str, Any]] = []
    config_error = False
    summary_status = "success"

    try:
        raw, source_name = _read_credential_raw()
        if not raw:
            config_error = True
            exit_code = 2
            summary_status = "configuration-error"
            log(f"{ICON_FAIL} 未配置必填环境变量 {CRED_ENV}")
            log(
                f"获取方式: 在青龙环境变量中新增 {CRED_ENV}，"
                "每行一个账号，格式 用户名&密码"
            )
            log(f"账号数量：0")
        else:
            log(f"凭据来源: {source_name}（内容已脱敏）")
            try:
                accounts = parse_accounts(raw)
            except ValueError as exc:
                config_error = True
                exit_code = 2
                summary_status = "configuration-error"
                log(f"{ICON_FAIL} 账号解析失败: {exc}")
                accounts = []

            log(f"账号数量：{len(accounts)}")
            if not config_error and not accounts:
                config_error = True
                exit_code = 2
                summary_status = "configuration-error"
                log(f"{ICON_FAIL} 未解析到任何有效账号")

            if not config_error:
                total = len(accounts)
                for idx, acc in enumerate(accounts, start=1):
                    if dry:
                        ar = run_account_dry(idx, total, acc)
                    else:
                        ar = run_account_live(idx, total, acc)
                    account_results.append(ar)

                failed = [a for a in account_results if not a.get("ok")]
                succeeded = [a for a in account_results if a.get("ok")]
                if failed and succeeded:
                    summary_status = "partial-failure"
                    exit_code = 1
                elif failed:
                    summary_status = "failure"
                    exit_code = 1
                else:
                    summary_status = "dry-run" if dry else "success"
                    exit_code = 0
    except Exception as exc:
        config_error = True
        exit_code = 2
        summary_status = "configuration-error"
        log(f"{ICON_FAIL} 未处理异常: {type(exc).__name__}（详情已抑制）")

    # 任务统计
    task_end = _now()
    elapsed_ms = int((task_end - task_start).total_seconds() * 1000)
    ok_count = sum(1 for a in account_results if a.get("ok"))
    fail_count = sum(1 for a in account_results if not a.get("ok"))
    total_accounts = len(account_results)

    sub_success = sum(
        int((a.get("stats") or {}).get("success") or 0) for a in account_results
    )
    sub_fail = sum(
        int((a.get("stats") or {}).get("failed") or 0) for a in account_results
    )
    sub_skip = sum(
        int((a.get("stats") or {}).get("skipped") or 0) for a in account_results
    )
    sub_done = sum(
        int((a.get("stats") or {}).get("alreadyComplete") or 0)
        for a in account_results
    )
    tasks = {"total": sub_success + sub_done + sub_skip + sub_fail,
             "success": 0 if dry else sub_success, "alreadyComplete": sub_done,
             "skipped": sub_skip, "failure": sub_fail, "dryRunPassed": sub_success if dry else 0}
    log_final_totals(account_results, dry, sub_success, sub_done, sub_skip, sub_fail)
    log(f"⏱️ 总耗时：{elapsed_ms / 1000:.3f} 秒")
    log(f"🕐 完成时间：{_iso(task_end)}")

    # 通知正文（脱敏）
    if dry and not config_error:
        event = "dry-run"
    elif config_error:
        event = "configuration-error"
    elif fail_count and ok_count:
        event = "partial-failure"
    elif fail_count:
        event = "failure"
    else:
        event = "success"

    lines = [
        f"任务: {SCRIPT_NAME}",
        f"模式: {mode}",
        f"账号总数: {total_accounts if not config_error else 0}",
        f"成功: {ok_count}",
        f"失败: {fail_count}",
        f"状态: {summary_status}",
    ]
    for a in account_results:
        lines.append(
            f"- {a.get('identity')}: {a.get('status')} / {a.get('message', '')[:80]}"
        )
    body = "\n".join(lines)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    notify_status = send_notification(SCRIPT_NAME, (body + "\n" + _ql_run_footer))
    log(f"📢 通知状态：{notify_status}")


    log_final_state(summary_status)
    task_summary = {
        "script": SCRIPT_NAME,
        "catalogId": CATALOG_ID,
        "mode": mode,
        "status": summary_status,
        "accountsTotal": total_accounts if not config_error else 0,
        "accountsSuccess": ok_count,
        "accountsFailed": fail_count,
        "taskStatistics": tasks,
        "elapsedMs": elapsed_ms,
        "notify": notify_status,
        "dryRun": dry,
        "exitCode": exit_code,
    }
    print(f"TASK_SUMMARY={json.dumps(task_summary, ensure_ascii=False)}")
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
