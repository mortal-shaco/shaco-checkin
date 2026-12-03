#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# name: RatioWatch 模型定价与分组监控
# cron: 54 * * * *
# qinglong-notification-tasks: 参数校验,查询账号,查询定价,比较基线
# 上游：a2474377708/RatioWatch app.py（483b5fcb949791e7df65ef4ad76c326824dc1efe）
# https://github.com/a2474377708/RatioWatch
#
# MIT License
#
# Copyright (c) 2026
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.


"""以现有登录态查询账户和模型价格。配置格式与获取方式见发布契约。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import asyncio
import builtins
import contextlib
import fcntl
import fnmatch
import hashlib
import importlib
import inspect
import io
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from subprocess import DEVNULL, run
from typing import NamedTuple

TITLE = "RatioWatch 模型定价与分组监控"
CATALOG_ID = "eb138ac2cad818a9"
SITES = {
    "anyrouter": "https://anyrouter.top",
    "agentrouter": "https://agentrouter.org",
    "agentrouter-mirror": "https://ps.air-outer.com",
}
TASKS = ("参数校验", "查询账号", "查询定价", "比较基线")
OUTCOMES = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
            "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
TIMEOUT = 20
MAX_RESPONSE = 8 * 1024 * 1024
MAX_STATE = 64 * 1024 * 1024
MAX_EVENTS = 300
SENSITIVE_TEXT = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]"
    r"|(?<![A-Za-z0-9])(?:\+?[0-9]{10,15}|\+[0-9]{1,3}(?:[ ()-]+[0-9]{2,4}){2,4})(?![A-Za-z0-9])"
    r"|(?:cookie|token|session|password|authorization|device[_ -]?id)\s*[:=]"
    r"|Bearer\s+[A-Za-z0-9._~-]+"
    r"|(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9._~-]{16,}",
    re.IGNORECASE,
)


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


class TaskError(Exception):
    pass


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise TaskError("命令参数无效，请使用 --help 查看可用选项")


class Account(NamedTuple):
    site: str
    user_id: str
    headers: dict
    secrets: frozenset

    @property
    def key(self):
        return hashlib.sha256(f"{self.site}:{self.user_id}".encode()).hexdigest()


def timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(message):
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def parse_account(line):
    prefix, delimiter, credential = line.partition("|")
    site, _, fields = prefix.strip().partition(":")
    user_id, separator, method = fields.partition(":")
    if not delimiter or not separator or site not in SITES or not re.fullmatch(r"[1-9][0-9]{0,18}", user_id):
        raise TaskError("账号行须填写受支持的站点、用户编号和凭据类型")
    credential = credential.strip()
    secrets = {credential}
    headers = {"New-Api-User": user_id}
    if method == "bearer" and re.fullmatch(r"[A-Za-z0-9._~+/\-]+=*", credential):
        headers["Authorization"] = f"Bearer {credential}"
    elif method == "cookie":
        cookies = {}
        for part in credential.split(";"):
            name, eq, value = part.strip().partition("=")
            if (not eq or name in cookies or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                    or not re.fullmatch(r"[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]*", value)):
                raise TaskError("Cookie 格式无效，请使用官方请求的 Cookie 头值")
            cookies[name] = value
            secrets.add(value)
        cookies.pop("new_api_refresh", None)
        if not cookies or not any(cookies.values()):
            raise TaskError("Cookie 缺少可用登录会话")
        headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in cookies.items())
    else:
        raise TaskError("凭据须为有效的 Cookie 或系统访问令牌")
    return Account(site, user_id, headers, frozenset(value for value in secrets if value))


def safe_label(value, secrets):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return None
    value = str(value)
    if (not value.strip() or len(value) > 256 or SENSITIVE_TEXT.search(value)
            or any(value == secret or (len(secret) >= 4 and secret in value) for secret in secrets)):
        return None
    return value


def valid_number(value):
    return (type(value) is int and abs(value) <= 10**100
            or type(value) is float and math.isfinite(value))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, account):
        self.account = account
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def get(self, path):
        origin = SITES[self.account.site]
        headers = {"Accept": "application/json", "Referer": origin + "/", **self.account.headers}
        request = urllib.request.Request(origin + path, headers=headers, method="GET")
        try:
            with self.opener.open(request, timeout=TIMEOUT) as response:
                if response.status != 200:
                    raise TaskError(f"站点返回 HTTP {response.status}")
                raw = response.read(MAX_RESPONSE + 1)
        except urllib.error.HTTPError as error:
            error.close()
            raise TaskError(f"站点返回 HTTP {error.code}，请检查对应站点的登录态") from None
        except (OSError, TimeoutError):
            raise TaskError("站点请求超时或连接中断") from None
        if len(raw) > MAX_RESPONSE:
            raise TaskError("站点响应超过读取上限")
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise TaskError("站点未返回有效 JSON，请在浏览器确认会话与站点可用性") from None
        if not isinstance(body, dict):
            raise TaskError("站点响应结构不符")
        return body

    def profile(self):
        body = self.get("/api/user/self")
        data = body.get("data")
        if body.get("success") is not True or not isinstance(data, dict) or not data:
            raise TaskError("账号查询未获业务确认，请检查登录态与用户编号")
        if "id" in data and str(data["id"]) != self.account.user_id:
            raise TaskError("官方返回的账号与配置编号不符")
        for key in ("display_name", "displayName", "nickname", "username", "public_uid", "publicUid", "uid"):
            label = safe_label(data.get(key), self.account.secrets)
            if label is not None:
                log(f"官方账号身份 {label}")
                break
        return data

    def pricing(self, profile):
        started = time.time_ns()
        snapshot = pricing_snapshot(self.get("/api/pricing"), profile, self.account.secrets)
        snapshot["observed_at_ns"] = started
        return snapshot


def pricing_snapshot(body, profile, secrets):
    if ("success" in body and body["success"] is not True
            or not isinstance(body.get("data"), list)
            or not isinstance(body.get("group_ratio"), dict)
            or not isinstance(body.get("usable_group"), dict)):
        raise TaskError("未取得有效的模型与分组定价")
    groups = body["group_ratio"]
    labels = body["usable_group"]
    if (any(safe_label(key, secrets) is None or not valid_number(value) or value < 0
            for key, value in groups.items())
            or any(safe_label(key, secrets) is None for key in labels)):
        raise TaskError("分组定价字段无效")
    models = {}
    known_groups = set(groups) | set(labels)
    for row in body["data"]:
        if not isinstance(row, dict):
            raise TaskError("模型定价格式无效")
        name = row.get("model_name") or row.get("model")
        permissions = row.get("enable_groups")
        if (not isinstance(name, str) or safe_label(name, secrets) is None or name in models
                or not isinstance(permissions, list)
                or any(not isinstance(group, str) or safe_label(group, secrets) is None
                       for group in permissions)):
            raise TaskError("模型名称或开放分组字段无效")
        model = {key: row.get(field) for key, field in RATIO_KEYS.items()}
        if (not any(model[value] is not None for value in ("ratio", "completion", "price"))
                or any(value is not None and (not valid_number(value) or value < 0)
                       for value in model.values())):
            raise TaskError("模型价格或倍率字段无效")
        model["groups"] = sorted(set(permissions))
        models[name] = model
        known_groups.update(permissions)
    user_group = safe_label(profile.get("group"), secrets) or ""
    return {"fetched_at": timestamp(), "groups": groups, "known_groups": sorted(known_groups),
            "user_group": user_group, "user_group_ratio": groups.get(user_group), "models": models}


RATIO_KEYS = {"ratio": "model_ratio", "completion": "completion_ratio",
              "price": "model_price", "quota_type": "quota_type"}
RATIO_FIELDS = (("ratio", "输入价"), ("completion", "补全价"), ("price", "按次价"))


def _event(site_key: str, kind: str, title: str, detail: str, level: str) -> dict:
    return {"ts": timestamp(), "site": site_key,
            "type": kind, "title": title, "detail": detail, "level": level}


def _fmt(value) -> str:
    if value is None:
        return "—"
    return f"{value:g}" if isinstance(value, (int, float)) else str(value)


# new-api 的计价约定：每 100 万 token 的美元价 = 倍率 × 2
# （quota = tokens × ratio，且 500000 quota = $1，所以 1e6 token 正好是 2×ratio 美元）
def _money(value: float, per_call: bool = False) -> str:
    return f"${value:,.4g}/次" if per_call else f"${value:,.2f}/M"


def _model_price(m: dict, gmul: float) -> str:
    """一个模型的展示价：按次计费的报单价，按 token 的报输入/补全每百万单价。"""
    try:
        if m.get("quota_type") == 1 and m.get("price") is not None:
            return _money(float(m["price"]), per_call=True)
        inp = float(m.get("ratio") or 0) * 2 * gmul
        out = inp * float(m.get("completion") or 0)
        return f"输入 {_money(inp)} · 补全 {_money(out)}"
    except (TypeError, ValueError):
        return ""


def _price_of(m: dict, field: str, gmul: float) -> float | None:
    try:
        if field == "price":
            return float(m.get("price") or 0)
        if field == "ratio":
            return float(m.get("ratio") or 0) * 2 * gmul
        return float(m.get("ratio") or 0) * float(m.get("completion") or 0) * 2 * gmul
    except (TypeError, ValueError):
        return None


def diff_snapshot(site_key: str, old: dict, new: dict) -> list[dict]:
    events: list[dict] = []

    # 1) 分组：倍率 / 增删（倍率表、中文标签、模型的 enable_groups 三处合起来看）
    old_groups, new_groups = old.get("groups") or {}, new.get("groups") or {}
    old_labels, labels = old.get("group_labels") or {}, new.get("group_labels") or {}
    old_known = set(old.get("known_groups") or [])
    new_known = set(new.get("known_groups") or [])
    legacy = "known_groups" not in old          # 老基线没这个字段，别误报「新增分组」

    old_ug = (old.get("user_group") or "").strip()
    new_ug = (new.get("user_group") or "").strip()
    old_ug_ratio = old.get("user_group_ratio")
    new_ug_ratio = new.get("user_group_ratio")
    moved = bool(old_ug and new_ug and old_ug != new_ug)   # 自己换组了
    own_group_names = {g for g in (old_ug, new_ug) if g}

    for name in sorted(set(old_groups) | set(new_groups) | set(old_labels)
                       | set(labels) | old_known | new_known):
        if name in own_group_names:
            continue                             # 自己所在的组由下面的 user_group 事件统一表述
        known_before = (name in old_groups or name in old_labels
                        or (not legacy and name in old_known))
        known_now = (name in new_groups or name in labels
                     or (not legacy and name in new_known))
        a, b = old_groups.get(name), new_groups.get(name)

        if not known_before and known_now:
            detail = f"新增 {name} {_fmt(b)}" if b is not None else f"新增 {name}（暂无倍率）"
            events.append(_event(site_key, "group_new", f"新增分组 {name}", detail, "info"))
        elif known_before and not known_now:
            events.append(_event(site_key, "group_gone", f"分组消失 {name}",
                                 f"{name} {_fmt(a)} → 消失", "warn"))
        elif a != b:
            level = "good" if (isinstance(b, (int, float)) and isinstance(a, (int, float))
                               and b < a) else "warn"
            events.append(_event(site_key, "group_ratio", f"分组倍率变化 {name}",
                                 f"{name} {_fmt(a)} → {name} {_fmt(b)}", level))

    # 自己所在的组：换组 or 倍率变动，统一成「旧组 旧倍率 → 新组 新倍率」
    if moved or (old_ug and new_ug and old_ug_ratio != new_ug_ratio):
        try:
            better = old_ug_ratio is not None and new_ug_ratio is not None and new_ug_ratio < old_ug_ratio
        except (TypeError, ValueError):
            better = False
        title = "用户组变更" if moved else "用户组倍率变动"
        detail = f"{old_ug} {_fmt(old_ug_ratio)} → {new_ug} {_fmt(new_ug_ratio)}"
        events.append(_event(site_key, "user_group", title, detail,
                             "good" if better else "warn"))

    # 3) 模型上新 / 下线
    gmul = 1.0
    try:
        gmul = float(1 if new.get("user_group_ratio") is None else new["user_group_ratio"])
    except (TypeError, ValueError):
        gmul = 1.0

    old_models, new_models = old.get("models") or {}, new.get("models") or {}
    for name in sorted(set(new_models) - set(old_models)):
        m = new_models[name]
        price = _model_price(m, gmul) or f"输入价 {_fmt(m.get('ratio'))}"
        events.append(_event(site_key, "model_new", f"新模型 {name}", price, "good"))
    for name in sorted(set(old_models) - set(new_models)):
        events.append(_event(site_key, "model_gone", f"模型下线 {name}",
                             "已从定价表移除", "warn"))

    # 4) 模型倍率 / 5) 开放分组
    for name in sorted(set(old_models) & set(new_models)):
        a, b = old_models[name], new_models[name]
        for field, label in RATIO_FIELDS:
            if a.get(field) != b.get(field):
                before = _price_of(a, field, gmul)
                after = _price_of(b, field, gmul)
                if before is None or after is None:
                    detail = f"{_fmt(a.get(field))} → {_fmt(b.get(field))}"
                else:
                    per_call = field == "price"
                    detail = f"{_money(before, per_call)} → {_money(after, per_call)}"
                events.append(_event(site_key, "model_ratio", f"{name} {label}变动",
                                     detail, "warn"))
        if a.get("quota_type") != b.get("quota_type"):
            events.append(_event(site_key, "model_ratio", f"{name} 计费方式变动",
                                 _model_price(b, gmul), "warn"))
        if (a.get("groups") or []) != (b.get("groups") or []):
            added = set(b.get("groups") or []) - set(a.get("groups") or [])
            removed = set(a.get("groups") or []) - set(b.get("groups") or [])
            bits = []
            if added:
                bits.append("开放给 " + ", ".join(sorted(added)))
            if removed:
                bits.append("关闭给 " + ", ".join(sorted(removed)))
            events.append(_event(site_key, "model_groups", f"{name} 可用分组变化",
                                 "；".join(bits), "info"))
    return events




def load_state(path):
    try:
        with path.open("rb") as handle:
            data = handle.read(MAX_STATE + 1)
        if len(data) > MAX_STATE:
            raise TaskError("基线文件超过读取上限")
        state = json.loads(data)
        if state.get("version") != 1 or not isinstance(state.get("accounts"), dict):
            raise TaskError("基线文件结构不符")
        return state
    except FileNotFoundError:
        return {"version": 1, "accounts": {}}
    except (AttributeError, ValueError, RecursionError, OSError):
        raise TaskError("基线文件读取失败，请检查文件和权限") from None


def save_state(path, state):
    data = json.dumps(state, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if len(data) > MAX_STATE:
        raise TaskError("基线超过保存上限")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ratiowatch-", delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except OSError:
        raise TaskError("基线保存失败，请检查文件和权限") from None
    finally:
        if tmp is not None:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)


def baseline(account, path, snapshot, reset):
    if snapshot is None:
        previous = load_state(path)["accounts"].get(account.key)
        if previous is None:
            raise TaskError("尚无该账号的定价基线")
        saved = previous["snapshot"]
        return (f"已保存基线，模型 {len(saved['models'])} 个、分组 {len(saved['known_groups'])} 个"
                f"、历史变动 {len(previous['events'])} 项")
    lock_path = path.with_name(path.name + ".lock")
    try:
        with lock_path.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            state = load_state(path)
            previous = state["accounts"].get(account.key)
            saved = previous["snapshot"] if previous else None
            if saved and saved["observed_at_ns"] > snapshot["observed_at_ns"]:
                raise TaskError("已有更新的基线，本次结果未覆盖")
            events = diff_snapshot(account.site, saved, snapshot) if saved and not reset else []
            history = (previous["events"] if previous else []) + events
            state["accounts"][account.key] = {"snapshot": snapshot, "events": history[-MAX_EVENTS:]}
            save_state(path, state)
    except BlockingIOError:
        raise TaskError("另一个进程正在更新监控基线") from None
    except OSError:
        raise TaskError("基线锁不可用，请检查状态目录权限") from None
    for event in events:
        log(f"  {event['title']}　{event['detail']}")
    if reset or not saved:
        return "已保存定价基线"
    return f"定价核验通过，发现 {len(events)} 项变动"


# 独立子进程为青龙的可选旧版通知入口提供超时，并隔离输出。
NOTIFY_WORKER = """
import importlib
import importlib.util
import inspect
import json
import asyncio
import os
import sys
from pathlib import Path

def legacy_sender():
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    roots = ([Path(configured)] if configured else []) + [Path("/ql/data/scripts"), Path("/ql/scripts")]
    for root in roots:
        path = root / "notify.py"
        if not path.is_file():
            continue
        try:
            sys.path.insert(0, str(root))
            spec = importlib.util.spec_from_file_location("ratiowatch_ql_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            sender = getattr(module, "send", None)
            if callable(sender):
                return sender
        except (Exception, SystemExit):
            pass
        finally:
            sys.path.pop(0)
    return None

async def resolve(result):
    return await result

sender = legacy_sender()
if sender is None:
    sys.exit(3)
try:
    result = sender(*json.load(sys.stdin))
    if inspect.isawaitable(result):
        result = asyncio.run(resolve(result))
except (Exception, SystemExit):
    sys.exit(4)
sys.exit(4 if result is False else 0)
"""


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED or switch not in ENABLED | {"", "auto"}:
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return switch in ENABLED
    script = Path(__file__)
    paths = {CATALOG_ID, script.name.lower(), f"scripts/{script.name.lower()}"}
    if "scripts" in script.parts:
        parts = script.parts
        index = max(i for i, part in enumerate(parts) if part == "scripts")
        paths.add("/".join(parts[index:]).lower())
        paths.add("/".join(parts[index + 1:]).lower())
    return any(fnmatch.fnmatchcase(identity, selector)
               for selector in re.split(r"[,;\s]+", selectors.lower()) if selector
               for identity in paths)


async def await_notification(value):
    return await asyncio.wait_for(value, timeout=TIMEOUT)


def notify(body, allowed):
    if not allowed or not notification_enabled():
        return "未启用"
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            api = globals().get("QLAPI") or getattr(builtins, "QLAPI", None)
            if api is None:
                try:
                    api = importlib.import_module("QLAPI")
                except (Exception, SystemExit):
                    api = None
            sender = getattr(api, "systemNotify", None)
            if callable(sender):
                result = sender(TITLE, body)
                if inspect.isawaitable(result):
                    result = asyncio.run(await_notification(result))
                return "发送失败" if result is False else "已发送"
        env = os.environ.copy()
        env.pop("RATIOWATCH_ACCOUNTS", None)
        result = run([sys.executable, "-c", NOTIFY_WORKER],
                     input=json.dumps([TITLE, body], ensure_ascii=False), text=True,
                     cwd=Path(__file__).resolve().parent, env=env, timeout=TIMEOUT,
                     stdout=DEVNULL, stderr=DEVNULL, check=False)
        return {0: "已发送", 3: "通知入口不可用"}.get(result.returncode, "发送失败")
    except (Exception, SystemExit):
        return "发送失败"


def empty_counts():
    return dict.fromkeys(OUTCOMES, 0)


def count_text(counts):
    return "、".join(f"{label} {counts[key]}" for key, (_, label) in OUTCOMES.items())


def stage_results(index, row, args, dry, state_path):
    start = time.monotonic()
    log(f"---- 账号 {index} ----")
    results = {}
    phase = 0

    def begin(task):
        log(f"账号 {index} · 阶段 {task + 1}/{len(TASKS)} · {TASKS[task]}")
        return time.monotonic()

    def complete(task, outcome, message, began):
        results[TASKS[task]] = (outcome, message)
        log(f"账号 {index} · 阶段 {task + 1} · {OUTCOMES[outcome][0]} {message}"
            f" · 耗时 {time.monotonic() - began:.2f} 秒")

    began = begin(phase)
    try:
        account = parse_account(row)
        complete(phase, "success", f"{account.site} 账号配置有效", began)
        if args.site and account.site not in args.site:
            defer_reason = "站点已筛除"
        elif dry:
            defer_reason = "断网预演"
        elif args.status:
            defer_reason = "读取本地基线"
        else:
            defer_reason = None
        if defer_reason:
            for phase in (1, 2):
                began = begin(phase)
                complete(phase, "skipped", defer_reason, began)
            phase = 3
            began = begin(phase)
            if args.status and not dry and defer_reason == "读取本地基线":
                complete(phase, "success", baseline(account, state_path, None, False), began)
            else:
                complete(phase, "skipped", defer_reason, began)
        else:
            phase = 1
            began = begin(phase)
            client = Client(account)
            profile = client.profile()
            quotas = [f"{label} {profile[key]:g}" for key, label in
                      (("quota", "剩余额度"), ("used_quota", "已用额度"))
                      if valid_number(profile.get(key))]
            complete(phase, "success", "账号状态已核验" + ("，" + "、".join(quotas) if quotas else ""), began)
            phase = 2
            began = begin(phase)
            snapshot = client.pricing(profile)
            complete(phase, "success", f"模型 {len(snapshot['models'])} 个、分组 {len(snapshot['known_groups'])} 个", began)
            phase = 3
            began = begin(phase)
            complete(phase, "success", baseline(account, state_path, snapshot, args.baseline), began)
    except Exception as error:
        message = str(error) if isinstance(error, TaskError) else "执行异常，阶段未完成"
        complete(phase, "failed", message, began)
        for phase in range(phase + 1, len(TASKS)):
            began = begin(phase)
            complete(phase, "skipped", "前置阶段失败", began)

    counts = empty_counts()
    for outcome, _ in results.values():
        counts[outcome] += 1
    log(f"账号 {index} 统计 · 共 {len(TASKS)} 项 · {count_text(counts)}"
        f" · 耗时 {time.monotonic() - start:.2f} 秒")
    if counts["failed"]:
        status = "failed"
    elif results[TASKS[-1]][0] == "success":
        status = "success"
    else:
        status = "skipped"
    return status, results


def main(argv=None):
    started = time.monotonic()
    dry_value = os.getenv("RATIOWATCH_DRY_RUN", "").strip().lower()
    dry = dry_value in ENABLED
    print(f"========== {TITLE} ==========", flush=True)
    log(f"开始时间 {timestamp()}")
    log(f"运行模式 {'断网预演' if dry else '正式运行'}")
    rows = [row for row in os.getenv("RATIOWATCH_ACCOUNTS", "").split("\n") if row.strip()]
    log(f"账号数量 {len(rows)}")
    config_error = None
    parser = ArgumentParser(description=TITLE, add_help=False, allow_abbrev=False)
    parser.add_argument("action", choices=["watch"], nargs="?")
    parser.add_argument("--help", "-h", action="store_true", help="显示帮助")
    parser.add_argument("--site", action="append", choices=SITES, help="只处理所选站点，可重复指定")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--baseline", action="store_true", help="仅重建对应账号的基线")
    mode.add_argument("--status", action="store_true", help="只读取本地基线")
    reports = []
    task_details = {task: empty_counts() for task in TASKS}
    allow_notification = not dry
    try:
        args = parser.parse_args(argv)
        allow_notification = allow_notification and not args.help and not args.status
        if args.help:
            parser.print_help()
        elif dry_value and dry_value not in ENABLED | DISABLED:
            allow_notification = False
            raise TaskError("RATIOWATCH_DRY_RUN 开关无效，请使用 1 或 0")
        elif not rows:
            raise TaskError("缺少 RATIOWATCH_ACCOUNTS 账号配置")
        else:
            custom_path = os.getenv("RATIOWATCH_STATE_FILE", "").strip()
            state_path = Path(custom_path).expanduser() if custom_path else Path(__file__).with_name("ratiowatch_state.json")
            for index, row in enumerate(rows, 1):
                account_status, results = stage_results(index, row, args, dry, state_path)
                reports.append((account_status, results))
                for task, (outcome, _) in results.items():
                    task_details[task][outcome] += 1
    except (TaskError, OSError, RuntimeError) as error:
        config_error = str(error) if isinstance(error, TaskError) else "无法解析状态文件位置"
        log(f"❌ {config_error}")

    totals = {status: sum(report[0] == status for report in reports)
              for status in ("success", "failed", "skipped")}
    if config_error:
        status = "configuration-error"
    elif args.help:
        status = "help"
    elif totals["failed"]:
        status = "partial-failure" if totals["success"] else "failure"
    elif dry and totals["skipped"]:
        status = "dry-run"
    elif totals["success"]:
        status = "success"
    else:
        status = "failure"

    lines = [f"账号共 {len(rows)} 个，成功 {totals['success']}，跳过 {totals['skipped']}，失败 {totals['failed']}"]
    if config_error:
        lines.append(config_error)
    lines.extend(f"{task} · {count_text(counts)}" for task, counts in task_details.items())
    for index, (_, results) in enumerate(reports, 1):
        details = "；".join(f"{task} {message}" for task, (outcome, message) in results.items()
                          if outcome != "skipped")
        lines.append(f"账号 {index} · {details}")
    print("---------- 任务统计 ----------", flush=True)
    for line in lines[:len(TASKS) + 1 + bool(config_error)]:
        log(line)
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    delivery = notify(("\n".join(lines) + "\n" + _ql_run_footer), allow_notification)
    log(f"青龙通知 {delivery}")
    log(f"完成时间 {timestamp()} · 总耗时 {time.monotonic() - started:.2f} 秒")
    status_labels = {"success": "成功", "dry-run": "预演通过", "help": "已显示帮助",
                     "partial-failure": "部分失败", "failure": "失败", "configuration-error": "配置错误"}
    log(f"最终状态 {status_labels[status]}")
    if status == "dry-run":
        print("DRY_RUN_OK", flush=True)
    elif status == "success" and not args.status:
        log("正式监控已核验")
    print("TASK_SUMMARY=" + json.dumps({"status": status, "dry_run": dry, "account_count": len(rows),
          "accounts": totals, "task_details": task_details}, ensure_ascii=False, separators=(",", ":")),
          flush=True)
    print(_ql_run_footer, flush=True)
    return 0 if status in {"success", "dry-run", "help"} else 1


if __name__ == "__main__":
    sys.exit(main())
