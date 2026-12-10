#!/usr/bin/env python3
# name: 库街区签到
# cron: 55 9 * * *
# qinglong-notification-tasks: 游戏签到奖励,社区签到
# SPDX-License-Identifier: MIT
"""
上游作者与仓库：leeezep/kurobbs_auto_checkin
https://github.com/leeezep/kurobbs_auto_checkin
来源提交：0d577a16b4c0887b2450af4bd961f7b215b7af74
来源文件：auto_checkin.py、ext_notification.py、logging_utils.py、settings.py

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import asyncio
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase
from http.client import HTTPException
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import re
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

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


TITLE = "库街区签到"
CATALOG_ID = "bc3bf5be2c36b722"
API_BASE = "https://api.kurobbs.com"
BEIJING = timezone(timedelta(hours=8))
TASKS = {"game": "游戏签到奖励", "community": "社区签到"}
STATUS_LABELS = {
    "success": ("✅", "成功"),
    "already_complete": ("☑️", "已完成"),
    "skipped": ("⏭️", "跳过"),
    "failed": ("❌", "失败"),
}
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
ALREADY_SIGNED = {
    "已签到",
    "今日已签到",
    "今天已签到",
    "今日已经签到",
    "您今天已经签到",
    "请勿重复签到",
    "今日已签到，请勿重复签到",
    "签到奖励已领取",
    "今日签到奖励已领取",
}
PHONE_PATTERN = re.compile(r"(?<![0-9])(?:\+?86[ -]?)?1[3-9][0-9]{9}(?![0-9])")
UNSAFE_IDENTITY = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]")


class TaskError(Exception):
    """包含可安全输出的固定错误说明。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(opener, request, timeout):
    try:
        with opener.open(request, timeout=timeout) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"HTTP 请求失败（{response.status}）")
            raw = response.read(262_145)
        if len(raw) > 262_144:
            raise TaskError("接口响应超过 256 KiB")
        result = json.loads(raw)
    except HTTPError as error:
        error.close()
        raise TaskError(f"HTTP 请求失败（{error.code}）") from None
    except TimeoutError:
        raise TaskError("接口请求超时") from None
    except (OSError, HTTPException):
        raise TaskError("接口网络请求失败") from None
    except (ValueError, RecursionError):
        raise TaskError("接口响应格式无效") from None
    if not isinstance(result, dict):
        raise TaskError("接口响应格式无效")
    return result


def log_stage(number, status, detail, started):
    icon, _ = STATUS_LABELS[status]
    print(f"[{datetime.now():%H:%M:%S}] 阶段 {number} {icon} {detail}（{monotonic() - started:.2f} 秒）")


def id_value(value, *, allow_zero=False):
    if type(value) is int and (value > 0 or allow_zero and value == 0):
        return value
    if isinstance(value, str) and value and value.isascii() and value.isdecimal():
        if allow_zero or value.lstrip("0"):
            return value
    raise TaskError("接口缺少有效账号或角色字段")


class KuroClient:
    def __init__(self, token, debug):
        self.debug = debug
        self.opener = build_opener(NoRedirect())
        self.headers = {
            "osversion": "Android",
            "countrycode": "CN",
            "model": "2211133C",
            "source": "android",
            "lang": "zh-Hans",
            "version": "1.0.9",
            "versioncode": "1090",
            "token": token,
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "okhttp/3.10.0",
        }

    def post(self, path, form, stage):
        started = monotonic()
        request = Request(API_BASE + path, data=urlencode(form).encode("ascii"), headers=self.headers, method="POST")
        result = request_json(self.opener, request, 15)
        code = result.get("code")
        flag = result.get("success")
        if type(code) is not int or (flag is not None and type(flag) is not bool):
            raise TaskError("接口缺少有效业务状态")
        if self.debug:
            print(f"[{datetime.now():%H:%M:%S}] 阶段 {stage} ℹ️ 调试：业务状态字段格式有效"
                  f"（{monotonic() - started:.2f} 秒）")
        return result

    def read(self, path, form, stage):
        result = self.post(path, form, stage)
        if not business_success(result, allow_missing_flag=True):
            raise TaskError("业务接口未确认查询成功")
        if not isinstance(result.get("data"), dict):
            raise TaskError("接口缺少查询数据")
        return result["data"]

    def profile(self):
        profile = self.read("/user/mineV2", {"type": 1}, 1).get("mine")
        if not isinstance(profile, dict):
            raise TaskError("接口缺少个人资料")
        user_id = id_value(profile.get("userId"))
        return user_id, profile

    def default_role(self, user_id):
        roles = self.read("/gamer/role/default", {"queryUserId": user_id}, 2).get("defaultRoleList")
        if not isinstance(roles, list) or not roles:
            raise TaskError("账号没有可用的默认游戏角色")
        role = roles[0]
        if not isinstance(role, dict):
            raise TaskError("首个默认游戏角色格式无效")
        role_user = id_value(role.get("userId"))
        if str(role_user).lstrip("0") != str(user_id).lstrip("0"):
            raise TaskError("默认游戏角色与当前账号不匹配")
        server = role.get("serverId")
        if not (isinstance(server, str) and server.strip() and server.isprintable()):
            server = id_value(server, allow_zero=True)
        return {
            "gameId": id_value(role.get("gameId")),
            "serverId": server,
            "roleId": id_value(role.get("roleId")),
            "userId": role_user,
        }

    def game_sign(self, role):
        month = f"{datetime.now(BEIJING).month:02d}"
        return self.post("/encourage/signIn/v2", {**role, "reqMonth": month}, 3)

    def community_sign(self):
        return self.post("/user/signIn", {"gameId": 2}, 4)


def business_success(result, *, allow_missing_flag=False):
    flag = result.get("success")
    return flag is True or (allow_missing_flag and flag is None and result["code"] == 200)


def is_sensitive(value, secrets):
    return any(value == secret or (len(secret) >= 6 and secret in value) for secret in secrets)


def identity_text(user_id, profile, secrets):
    identity = []
    for field in ("nickname", "nickName", "userName", "username", "displayName"):
        name = profile.get(field)
        if (isinstance(name, str) and name.strip() and not UNSAFE_IDENTITY.search(name)
                and not is_sensitive(name, secrets) and not PHONE_PATTERN.search(name)):
            identity.append(f"昵称 {name}")
            break
    if not is_sensitive(str(user_id), secrets):
        identity.append(f"公开用户 ID {user_id}")
    return "，".join(identity)


def sign_task(stage, name, action):
    started = monotonic()
    try:
        result = action()
        message = result.get("msg")
        if business_success(result):
            status, detail = "success", "签到成功"
        elif isinstance(message, str) and message.strip().rstrip("。！! ") in ALREADY_SIGNED:
            status, detail = "already_complete", "服务端确认已签到或已领取"
        else:
            raise TaskError("业务接口未确认签到成功")
    except TaskError as error:
        status, detail = "failed", str(error)
    log_stage(stage, status, f"{name}：{detail}", started)
    return status, detail


def game_task(client, secrets):
    stage = 1
    started = monotonic()
    try:
        user_id, profile = client.profile()
        identity = identity_text(user_id, profile, secrets)
        log_stage(stage, "success", "查询个人资料成功" + (f"，{identity}" if identity else ""), started)
        stage = 2
        started = monotonic()
        role = client.default_role(user_id)
        log_stage(stage, "success", "已核对首个默认游戏角色", started)
    except TaskError as error:
        log_stage(stage, "failed", str(error), started)
        log_stage(3, "failed", "游戏签到奖励：前置查询失败", monotonic())
        return "failed", str(error)
    return sign_task(3, TASKS["game"], lambda: client.game_sign(role))


def valid_token(token):
    return token.isascii() and token.isprintable() and not any(char.isspace() for char in token)


def account_tasks(token, selected, dry_run, debug, secrets, config_error):
    token_error = not valid_token(token)
    client = None if dry_run or config_error or token_error else KuroClient(token, debug)
    outcomes = {}
    for key, name in TASKS.items():
        stage = 3 if key == "game" else 4
        started = monotonic()
        if config_error:
            status, detail = "skipped", "配置有误"
        elif key not in selected:
            status, detail = "skipped", "任务未启用"
        elif token_error:
            status, detail = "failed", "TOKEN 格式无效"
        elif dry_run:
            detail = "预演个人资料、默认角色和游戏奖励请求" if key == "game" else "预演社区签到请求"
            status = "skipped"
        else:
            outcomes[name] = (game_task(client, secrets) if key == "game"
                              else sign_task(stage, name, client.community_sign))
            continue
        log_stage(stage, status, f"{name}：{detail}", started)
        outcomes[name] = status, detail
    return outcomes


def tally(statuses):
    counts = dict.fromkeys(STATUS_LABELS, 0)
    for status in statuses:
        counts[status] += 1
    return counts


def account_status(counts):
    for status in ("failed", "success", "already_complete", "skipped"):
        if counts[status]:
            return status
    return "skipped"


def count_text(counts):
    return "，".join(f"{label} {counts[key]}" for key, (_, label) in STATUS_LABELS.items())


def summary_body(accounts, task_details, results, config_error, footer):
    lines = [f"账号统计 · 总数：{sum(accounts.values())}，{count_text(accounts)}"]
    if config_error:
        lines.append(f"配置错误：{config_error}")
    for name, counts in task_details.items():
        lines.append(f"{name} · 总数：{sum(counts.values())}，{count_text(counts)}")
        for index, outcomes in enumerate(results, 1):
            status, detail = outcomes[name]
            lines.append(f"账号 {index} · {STATUS_LABELS[status][1]}：{detail}")
    return "\n".join([*lines, footer])


def notification_enabled():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in ON | {"auto"}:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return True
    script = Path(__file__)
    names = {CATALOG_ID, script.name, f"scripts/{script.name}"}
    for parent in script.parents:
        if parent.name == "scripts":
            names.add(script.relative_to(parent.parent).as_posix())
            names.add(script.relative_to(parent).as_posix())
            break
    return any(fnmatchcase(name, pattern) for pattern in re.split(r"[,;\s]+", selection)
               if pattern for name in names)


def ql_system_notify():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    if api is None:
        try:
            api = importlib.import_module("QLAPI")
        except ModuleNotFoundError as error:
            if error.name != "QLAPI":
                raise
    send = getattr(api, "systemNotify", None)
    return send if callable(send) else None


def panel_notify():
    try:
        notify = importlib.import_module("notify")
    except ModuleNotFoundError as error:
        if error.name != "notify":
            raise
    else:
        send = getattr(notify, "send", None)
        if callable(send):
            return send

    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory) / "notify.py")
    for path in paths:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("_qinglong_panel_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
    return None


async def await_delivery(result):
    return await asyncio.wait_for(result, timeout=15)


def deliver_legacy(body):
    bark_key = os.getenv("BARK_DEVICE_KEY")
    bark_url = os.getenv("BARK_SERVER_URL")
    server_key = os.getenv("SERVER3_SEND_KEY")
    if bark_key and bark_url:
        url = urlsplit(bark_url)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.password is not None or url.query or url.fragment):
            raise TaskError("Bark 地址必须是无认证信息的 HTTPS 服务地址")
        path = "/".join(quote(text, safe="") for text in (bark_key, TITLE, body))
        request = Request(bark_url.rstrip("/") + "/" + path, method="GET")
        result = request_json(build_opener(NoRedirect()), request, 10)
        return "Bark 已提交" if result.get("code") == 200 else "Bark 提交失败"
    if server_key:
        matched = re.fullmatch(r"sctp([0-9]+)t[A-Za-z0-9_-]+", server_key)
        if not matched:
            raise TaskError("Server酱3 发送密钥格式无效")
        url = f"https://{matched[1]}.push.ft07.com/send/{server_key}.send"
        data = json.dumps({"title": TITLE, "desp": body, "tags": "Github Action|库街区"}).encode("utf-8")
        request = Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
        result = request_json(build_opener(NoRedirect()), request, 10)
        return "Server酱3 已提交" if result.get("code") == 0 else "Server酱3 提交失败"
    return "通知渠道不可用"


def send_notification(body, dry_run):
    if dry_run:
        return "断网预演，未发送"
    if not notification_enabled():
        return "未启用"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            if send := ql_system_notify():
                payload = {"title": TITLE, "content": body}
                try:
                    inspect.signature(send).bind(payload)
                except TypeError:
                    result = send(TITLE, body)
                except ValueError:
                    result = send(payload)
                else:
                    result = send(payload)
            elif send := panel_notify():
                result = send(TITLE, body)
            else:
                return deliver_legacy(body)
            if inspect.isawaitable(result):
                result = asyncio.run(await_delivery(result))
            if result is False or (isinstance(result, dict) and
                                   (result.get("success") is False or result.get("code") not in {None, 0, 200})):
                return "青龙通知提交失败"
            return "青龙通知已提交"
    except (Exception, SystemExit):
        return "通知提交失败"


def choose_footer(dry_run, secrets):
    try:
        footer, _ = random_text(dry_run=dry_run)
    except HTTPException:
        footer, _ = random_text(dry_run=True)
    if is_sensitive(footer, secrets) or PHONE_PATTERN.search(footer):
        safe_defaults = [text for text in _QL_RANDOM_TEXT_FALLBACKS if not is_sensitive(text, secrets)]
        footer, _ = random_text(safe_defaults or ("本轮任务结束。",), dry_run=True)
    return footer


def print_counts(label, counts):
    print(f"{label} · 总数：{sum(counts.values())}")
    for key, (icon, name) in STATUS_LABELS.items():
        print(f"{icon} {label} · {name}：{counts[key]}")


def main():
    started = monotonic()
    token_lines = os.getenv("TOKEN", "").split("\n")
    tokens = list(dict.fromkeys(line.strip() for line in token_lines if line.strip()))
    secrets = [*tokens, *(value for key in ("BARK_DEVICE_KEY", "BARK_SERVER_URL", "SERVER3_SEND_KEY")
                          if (value := os.getenv(key)))]
    run_mode = os.getenv("KUROBBS_DRY_RUN", "0").strip().lower()
    dry_run = run_mode not in OFF
    debug = os.getenv("DEBUG", "").strip().lower() in ON
    selected = {item.strip().lower() for item in os.getenv("KUROBBS_TASKS", "game,community").split(",")}
    config_error = ""
    if run_mode not in ON | OFF:
        config_error = "KUROBBS_DRY_RUN 应设为 1 或 0"
    elif not tokens:
        config_error = "缺少 TOKEN，请每行填写一个账号的令牌"
    elif not selected <= TASKS.keys():
        config_error = "KUROBBS_TASKS 应填写 game、community 或 game,community"

    print(f"==== {TITLE} 开始 ====")
    print(f"开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"运行模式：{'断网预演' if dry_run else '正式运行'}")
    print(f"账号数量：{len(tokens)}")
    if config_error:
        print(f"[{datetime.now():%H:%M:%S}] 阶段 0 ❌ {config_error}（{monotonic() - started:.2f} 秒）")
    if tokens:
        print(f"账号批次计划：{len(tokens)}")

    results = []
    statuses = []
    for index, token in enumerate(tokens, 1):
        account_started = monotonic()
        print(f"==== 账号 {index}/{len(tokens)} 开始 ====")
        outcomes = account_tasks(token, selected, dry_run, debug, secrets, config_error)
        results.append(outcomes)
        counts = tally(status for status, _ in outcomes.values())
        result = account_status(counts)
        statuses.append(result)
        icon, label = STATUS_LABELS[result]
        print(f"[{datetime.now():%H:%M:%S}] {icon} 账号 {index}/{len(tokens)} {label}，"
              f"任务总数 {len(outcomes)}，{count_text(counts)}（{monotonic() - account_started:.2f} 秒）")
        print(f"==== 账号 {index}/{len(tokens)} 完成 ====")
        if index % 10 == 0 or index == len(tokens):
            print(f"账号批次进度：{index}/{len(tokens)}（{index / len(tokens):.0%}）")

    accounts = tally(statuses)
    task_details = {name: tally(record[name][0] for record in results) for name in TASKS.values()}
    task_totals = {status: sum(counts[status] for counts in task_details.values()) for status in STATUS_LABELS}
    failed = bool(config_error or accounts["failed"])
    if config_error:
        status, final = "configuration-error", "配置错误"
    elif failed and (task_totals["success"] or task_totals["already_complete"]):
        status, final = "partial-failure", "部分失败"
    elif failed:
        status, final = "failure", "失败"
    elif dry_run:
        status, final = "dry-run", "断网预演"
    else:
        status, final = "success", "成功"

    footer = choose_footer(dry_run, secrets)
    notification = send_notification(summary_body(accounts, task_details, results, config_error, footer), dry_run)
    print("📊 === 汇总统计 ===")
    print_counts("任务统计", task_totals)
    print_counts("账号统计", accounts)
    print(f"总耗时：{monotonic() - started:.2f} 秒")
    print(f"完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"最终状态：{final}")
    print(f"通知状态：{notification}")
    summary = {"status": status, "dry_run": dry_run, "accounts": len(tokens), **accounts,
               "task_details": task_details}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
