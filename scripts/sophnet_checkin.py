# -*- coding: utf-8 -*-
# name: SophNet 签到
# cron: 3 10 * * *
# new Env('SophNet 签到');
# 作者: zephyr_xiao
# 来源: zephyr-xiao/qinglong-script / sophnet_checkin/sophnet_checkin.py
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 刷新访问令牌,查询签到状态,执行每日签到,查询奖励统计,补领交互奖励
"""SophNet(www.sophnet.com) 福利中心每日签到，签到领 Token 奖励。
纯 API 模式，用 refreshToken 兑换短期 accessToken 后签到，无需浏览器/验证码。

SOPHNET_REFRESH_TOKEN 必填，每个非空行一个账号的 refreshToken，不使用 & 分账号。
获取方法：在已登录 SophNet 的浏览器 DevTools Console 执行
localStorage.getItem('sophnet-auth-tab-sync-v1')，读取 JSON 的 p.refreshToken。
SOPHNET_TIMEOUT 请求超时秒数，默认 30，范围 1 至 300。
SOPHNET_PROXY 可选 HTTP/HTTPS 代理地址，默认不读取系统代理。
SOPHNET_DEBUG 默认 false，仅增加脱敏 HTTP 状态日志。
SOPHNET_DRY_RUN=1 完全断网预演，通知仅模拟，不验证真实凭据。
SOPHNET_NOTIFY 默认 true；SOPHNET_NOTIFY_ONLY_FAIL 默认 false。
SOPHNET_INTERACT 默认 false；开启后查询交互进度并尝试补领已完成的福利奖励。
QINGLONG_NOTIFY 支持 auto/1/true/yes/on/0/false/no/off，默认 auto。
强制开启时发送所选脚本的所有结果；auto 同时服从脚本的通知开关。
QINGLONG_NOTIFY_SCRIPTS 若设置则替换默认选择，支持目录相对路径、文件名、
文件名通配符、目录编号 da2b7014b2824de3，以逗号、分号、空白分隔，空值关闭。
QINGLONG_NOTIFY_DIR 可选通知模块目录，支持 notify.py 或 sendNotify.js。
不输出凭据、原始响应或异常详情；TLS 校验失败立即失败。

MIT License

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
from contextlib import redirect_stderr, redirect_stdout
import fnmatch
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

TITLE = "SophNet 签到"
CATALOG_ID = "da2b7014b2824de3"
BASE_URL = "https://www.sophnet.com"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
TRUE_VALUES = {"1", "true", "yes", "y", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
TASK_NAMES = ("刷新访问令牌", "查询签到状态", "执行每日签到", "查询奖励统计", "补领交互奖励")
OUTCOMES = {"success": ("✅", "成功"), "already_complete": ("☑️", "已完成"),
            "skipped": ("⏭️", "跳过"), "failed": ("❌", "失败")}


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


def enabled(name, default=False):
    value = os.getenv(name, "").strip().lower()
    return default if not value else value in TRUE_VALUES


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


class TaskError(Exception):
    def __init__(self, message, auth=False):
        super().__init__(message)
        self.auth = auth


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self, timeout, proxy, debug):
        proxies = {"http": proxy, "https": proxy} if proxy else {}
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler(proxies),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
            NoRedirect())
        self.timeout = timeout
        self.debug = debug
        self.secrets = []

    def request(self, method, path, token=None, body=None, query=None):
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        payload = None
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
        if method == "POST":
            headers["Content-Type"] = "application/json"
        url = BASE_URL + path
        if query is not None:
            url += "?" + urllib.parse.urlencode(query)
        request = urllib.request.Request(url, data=payload,
                                         headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                if self.debug:
                    log(f"调试 {method} {path} HTTP {response.status}")
                if response.status != 200:
                    raise TaskError(f"HTTP {response.status}")
                raw = response.read(1048577)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            if self.debug:
                log(f"调试 {method} {path} HTTP {code}")
            if code == 429:
                raise TaskError("HTTP 429，服务限流") from None
            if 500 <= code <= 599:
                raise TaskError(f"HTTP {code}，服务端故障") from None
            raise TaskError(f"HTTP {code}，请求失败", auth=code == 401) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise TaskError("网络、超时、TLS 或请求配置错误") from None
        if len(raw) > 1048576:
            raise TaskError("响应超过大小限制")
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError):
            raise TaskError("响应不是有效 JSON") from None
        if not isinstance(data, dict) or type(data.get("status")) is not int:
            raise TaskError("响应业务状态格式异常")
        return data


def result_object(data):
    result = data.get("result")
    if not isinstance(result, dict):
        raise TaskError("响应缺少有效结果对象")
    return result


def check_status(data):
    if data["status"] != 0:
        if data["status"] == 10025:
            raise TaskError("登录已失效，请重新获取凭据", auth=True)
        raise TaskError("业务状态未确认成功")


def show_identity(result, secrets):
    """只展示明确的公开身份字段，不转储用户对象。"""
    objects = [result]
    for key in ("user", "userInfo", "profile"):
        if isinstance(result.get(key), dict):
            objects.append(result[key])
    private_fields = {
        "authorization", "cookie", "token", "refreshtoken", "accesstoken", "idtoken",
        "session", "sessionid", "phone", "phonenumber", "mobile", "mobilenumber",
        "deviceid", "deviceidentifier", "signature",
    }
    private_values = [str(value) for obj in objects for key, value in obj.items()
                      if key.lower() in private_fields and type(value) in (int, str)]
    for obj in objects:
        for key in ("nickname", "nickName", "username", "displayName", "publicUid", "uid"):
            value = obj.get(key)
            if not isinstance(value, (str, int)) or isinstance(value, bool):
                continue
            text = str(value)
            if not text or any(secret and secret in text for secret in (*secrets, *private_values)):
                continue
            if re.search(r"[\r\n\x00-\x1f]|(?<!\d)\+?\d[\d -]{9,}\d(?!\d)", text) and key not in ("publicUid", "uid"):
                continue
            # JSON 编码控制字符，保留公开身份原值，避免日志注入。
            log(f"官方账号身份 {key} {json.dumps(value, ensure_ascii=False)}")


def welfare(client, access):
    data = client.request("GET", "/api/sys/checkin/welfare", token=access)
    check_status(data)
    result = result_object(data)
    show_identity(result, client.secrets)
    return result


def nonnegative_number(value):
    return ((type(value) is int or type(value) is float and math.isfinite(value))
            and value >= 0)


def reward_statistics(result):
    checkin = result.get("checkIn")
    if not isinstance(checkin, dict):
        return ""
    parts = []
    for key, label in (("tokenBalance", "可提现 Tokens"),
                       ("currentContinuousDays", "连续签到天数"),
                       ("totalCheckInDays", "累计签到天数")):
        value = checkin.get(key)
        if nonnegative_number(value):
            balance = f"{value} Tokens（{value // 1000}k Tokens）"
            parts.append(f"可提现 {balance}" if key == "tokenBalance" else f"{label} {value}")
    return "，".join(parts)


def is_confirmed(value):
    return value is True or type(value) is int and value == 1


def is_confirmed_false(value):
    return value is False or type(value) is int and value == 0


def refresh_access(client, refresh):
    data = client.request("POST", "/api/sys/login/refresh", body={"refreshToken": refresh})
    check_status(data)
    result = result_object(data)
    token = result.get("token")
    if not isinstance(token, str) or not token or re.search(r"[\x00-\x20\x7f]", token):
        raise TaskError("刷新响应缺少有效访问令牌")
    client.secrets.append(token)
    show_identity(result, client.secrets)
    return "success", token, "服务端已签发访问令牌"


def read_checkin(client, access):
    result = welfare(client, access)
    checkin = result.get("checkIn")
    checked_in = checkin.get("todayCheckedIn") if isinstance(checkin, dict) else None
    if is_confirmed(checked_in):
        detail = "福利状态显示今日已签到"
    elif is_confirmed_false(checked_in):
        detail = "福利状态显示今日未签到"
    else:
        detail = "福利响应未明确今日签到状态"
    return "success", result, detail


def do_checkin(client, access):
    data = client.request("POST", "/api/sys/checkin/do", token=access)
    if data["status"] != 1:
        check_status(data)
    if isinstance(data.get("result"), dict):
        show_identity(data["result"], client.secrets)
    if data["status"] == 1:
        return "already_complete", None, "今日已签到"
    return "success", None, "签到成功"


def interaction_tasks(result):
    daily = result.get("dailyTasks")
    if daily is None:
        return []
    tasks = daily.get("tasks") if isinstance(daily, dict) else None
    if not isinstance(tasks, list) or any(not isinstance(task, dict) for task in tasks):
        raise TaskError("交互任务列表格式异常")
    return [task for task in tasks if task.get("taskType") == "INTERACT"]


def earned_tokens(result):
    summary = result.get("tokenSummary")
    value = summary.get("totalEarned") if isinstance(summary, dict) else None
    return value if nonnegative_number(value) else None


def interaction_progress(tasks):
    rewarded = sum(is_confirmed(task.get("rewarded")) for task in tasks)
    incomplete = sum(not is_confirmed(task.get("completed")) and
                     not is_confirmed(task.get("rewarded")) for task in tasks)
    detail = f"共 {len(tasks)} 项，已发放 {rewarded} 项，待完成 {incomplete} 项"
    progress = [task["currentProgress"] for task in tasks
                if nonnegative_number(task.get("currentProgress"))]
    if progress:
        detail += f"，服务端累计进度 {max(progress)} 秒"
    return detail


def claim_interaction_rewards(client, access):
    before = welfare(client, access)
    tasks = interaction_tasks(before)
    if not tasks:
        return "skipped", None, "服务端未下发交互任务"
    if all(is_confirmed(task.get("rewarded")) for task in tasks):
        return "already_complete", None, interaction_progress(tasks)

    eligible = {}
    for task in tasks:
        rewarded = task.get("rewarded")
        if not is_confirmed(task.get("completed")) or is_confirmed(rewarded):
            continue
        if not is_confirmed_false(rewarded):
            raise TaskError("已完成交互任务的奖励状态未确认")
        key = task.get("taskKey")
        if type(key) not in (str, int) or isinstance(key, str) and not key.strip():
            raise TaskError("已完成交互任务缺少有效标识")
        eligible[str(key)] = key
    if not eligible:
        return "skipped", None, interaction_progress(tasks)

    submitted = set()
    failure = None
    for key, query_key in eligible.items():
        try:
            data = client.request("POST", "/api/sys/checkin/task/claim", token=access,
                                  query={"taskKey": query_key})
            check_status(data)
            submitted.add(key)
        except TaskError as exc:
            failure = exc
            if exc.auth:
                break
    if failure and (not submitted or failure.auth):
        raise TaskError(f"交互补领已受理 {len(submitted)}/{len(eligible)} 项，{failure}")

    try:
        after = welfare(client, access)
        final_tasks = interaction_tasks(after)
    except TaskError as exc:
        raise TaskError(f"交互补领已受理 {len(submitted)} 项，到账复查失败（{exc}）") from None
    rewarded = {str(task.get("taskKey")) for task in final_tasks
                if is_confirmed(task.get("rewarded"))}
    confirmed = len(submitted & rewarded)
    detail = f"确认到账 {confirmed}/{len(eligible)} 项，{interaction_progress(final_tasks)}"
    before_earned, after_earned = earned_tokens(before), earned_tokens(after)
    if before_earned is not None and after_earned is not None and after_earned >= before_earned:
        detail += f"，已获 Tokens 增加 {after_earned - before_earned}"
    if failure or confirmed != len(eligible):
        raise TaskError(detail + (f"，部分领取失败（{failure}）" if failure else "，到账状态未全部确认"))
    return "success", None, detail


def run_account(refresh, index, total, timeout, proxy, debug, dry, interact):
    started = time.monotonic()
    stages = {}
    warnings = 0
    log(f"账号 {index}/{total} 开始")

    def stage(number, action=None, *, outcome="skipped", detail="前置任务未完成"):
        name = TASK_NAMES[number - 1]
        heading = f"账号 {index} 阶段 {number}/{len(TASK_NAMES)} {name}"
        tick = time.monotonic()
        log(f"{heading} 开始")

        def record(result, message):
            icon, label = OUTCOMES[result]
            stages[name] = {"status": result, "detail": message}
            log(f"{icon} {heading} {label}，{message}，耗时 {time.monotonic() - tick:.2f} 秒")

        value = None
        if action is not None:
            try:
                outcome, value, detail = action()
            except TaskError as exc:
                record("failed", str(exc))
                raise
            except Exception:
                record("failed", "执行异常，详情已隐藏")
                raise
        record(outcome, detail)
        return value

    account_status = "skipped" if dry else "failed"
    already = False
    if dry:
        for number in range(1, len(TASK_NAMES) + 1):
            detail = "断网预演"
            if number == 5 and not interact:
                detail += "，未开启 SOPHNET_INTERACT"
            stage(number, detail=detail)
    else:
        try:
            client = Client(timeout, proxy, debug)
            client.secrets = [refresh]
        except Exception:
            stage(1, outcome="failed", detail="无法初始化安全连接")
        else:
            access = None
            auth_failed = False
            try:
                access = stage(1, lambda: refresh_access(client, refresh))
                before = {}
                try:
                    before = stage(2, lambda: read_checkin(client, access))
                except TaskError as exc:
                    if exc.auth:
                        raise
                    warnings += 1
                    log("⚠️ 状态读取失败，继续以签到接口的明确业务结果判定")
                checkin = before.get("checkIn")
                if isinstance(checkin, dict) and is_confirmed(checkin.get("todayCheckedIn")):
                    stage(3, outcome="already_complete", detail="今日已签到")
                    stats = reward_statistics(before)
                    stage(4, detail=f"复用签到前的福利状态，{stats}" if stats else "已使用签到前的福利状态")
                    if stats:
                        log(f"账号 {index} 奖励统计　{stats}")
                else:
                    stage(3, lambda: do_checkin(client, access))

                    def read_rewards():
                        result = welfare(client, access)
                        stats = reward_statistics(result)
                        return "success", None, stats or "已查询福利，响应未提供奖励数字"

                    try:
                        stage(4, read_rewards)
                    except TaskError as exc:
                        warnings += 1
                        auth_failed = exc.auth
                        log("⚠️ 签到已确认，奖励统计暂不可用")
                account_status = "success"
            except TaskError as exc:
                auth_failed = exc.auth
            except Exception:
                pass
            already = stages.get(TASK_NAMES[2], {}).get("status") == "already_complete"
            for number in range(len(stages) + 1, 5):
                stage(number)
            if not interact:
                stage(5, detail="未开启 SOPHNET_INTERACT")
            elif auth_failed and account_status == "success":
                stage(5, outcome="failed", detail="签到已确认，登录失效导致无法核查交互奖励")
                account_status = "failed"
            elif not access or auth_failed:
                stage(5, detail="缺少有效登录状态")
            else:
                try:
                    stage(5, lambda: claim_interaction_rewards(client, access))
                except Exception:
                    account_status = "failed"
        for number in range(len(stages) + 1, len(TASK_NAMES) + 1):
            stage(number)

    counts = {outcome: sum(item["status"] == outcome for item in stages.values())
              for outcome in OUTCOMES}
    counts["alreadyComplete"] = counts.pop("already_complete")
    counts.update(total=len(stages), warning=warnings)
    elapsed = round(time.monotonic() - started, 3)
    log(f"账号 {index} 统计　总任务 {counts['total']}，成功 {counts['success']}，"
        f"已完成 {counts['alreadyComplete']}，跳过 {counts['skipped']}，失败 {counts['failed']}，"
        f"警告 {warnings}，耗时 {elapsed:.2f} 秒，结果 {OUTCOMES[account_status][1]}")
    return {"account": index, "success": account_status == "success", "alreadyComplete": already,
            "status": account_status, "steps": counts, "stages": stages, "elapsedSeconds": elapsed}


NOTIFY_PYTHON = """
import asyncio
import importlib
import importlib.util
import inspect
import os
import sys

mode, target, title, body = sys.argv[1:]
try:
    if mode == "api":
        sys.path.insert(0, target)
        sender = getattr(importlib.import_module("QLAPI"), "systemNotify", None)
    else:
        sys.path.insert(0, os.path.dirname(target))
        spec = importlib.util.spec_from_file_location("qinglong_notify", target)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sender = getattr(module, "send", None)
except (Exception, SystemExit):
    sys.exit(2)
if not callable(sender):
    sys.exit(2)
try:
    result = sender(title, body)
    if inspect.isawaitable(result):
        result = asyncio.run(result)
except (Exception, SystemExit):
    sys.exit(1)
sys.exit(1 if result is False else 0)
"""

NOTIFY_JAVASCRIPT = """
const [path, title, body] = process.argv.slice(1);
let moduleObject = globalThis.QLAPI;
let send = moduleObject && moduleObject.systemNotify;
if (path) {
  try {
    moduleObject = require(path);
    send = moduleObject.sendNotify;
  } catch {
    process.exit(2);
  }
}
if (typeof send !== 'function') process.exit(2);
Promise.resolve().then(() => send.call(moduleObject, title, body))
  .then(result => process.exit(result === false ? 1 : 0), () => process.exit(1));
"""


def notification_body(summary):
    lines = [f"账号总数 {summary['accounts']}，成功 {summary['success']}，"
             f"跳过 {summary['skipped']}，失败 {summary['failed']}"]
    for name, counts in summary["task_details"].items():
        text = "，".join(f"{label} {counts[key]}" for key, (_, label) in OUTCOMES.items())
        lines.append(f"{name}　{text}")
    for result in summary["results"]:
        lines.append(f"账号 {result['account']}　{OUTCOMES[result['status']][1]}")
        for name, stage in result["stages"].items():
            lines.append(f"  {name}　{OUTCOMES[stage['status']][1]}，{stage['detail']}")
    if summary["status"] == "configuration-error":
        lines.append("配置错误，请检查 SOPHNET_REFRESH_TOKEN、SOPHNET_TIMEOUT 和 SOPHNET_PROXY 的格式")
    return "\n".join(lines)


def notification_commands(body):
    directory = str(Path(__file__).resolve().parent)
    yield [sys.executable, "-c", NOTIFY_PYTHON, "api", directory, TITLE, body]
    yield ["node", "-e", NOTIFY_JAVASCRIPT, "", TITLE, body]

    files = []
    try:
        spec = importlib.util.find_spec("notify")
        if spec and spec.origin:
            files.append(Path(spec.origin))
    except Exception:
        pass
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = os.getenv("QINGLONG_NOTIFY_DIR")
    if configured:
        directories.insert(0, Path(configured))
    for directory in directories:
        files.extend((directory / "notify.py", directory / "sendNotify.js"))
    seen = set()
    for path in files:
        try:
            if not path.is_file():
                continue
            path = path.resolve()
        except OSError:
            continue
        if path in seen:
            continue
        seen.add(path)
        if path.suffix == ".py":
            yield [sys.executable, "-c", NOTIFY_PYTHON, "module", str(path), TITLE, body]
        elif path.suffix == ".js":
            yield ["node", "-e", NOTIFY_JAVASCRIPT, str(path), TITLE, body]


def notify(summary, body, dry):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return "已关闭"
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is not None:
        names = {CATALOG_ID, Path(__file__).name, "sophnet_checkin.py",
                 "scripts/sophnet_checkin.py", "sophnet_checkin/sophnet_checkin.py", "output/candidate.py"}
        names.update(Path(__file__).as_posix().split("/scripts/", 1)[-1:])
        patterns = re.split(r"[,;\s]+", selectors.strip())
        if not any(fnmatch.fnmatchcase(name, pattern) for name in names for pattern in patterns if pattern):
            return "未列入通知名单"
    if switch not in TRUE_VALUES:
        if not enabled("SOPHNET_NOTIFY", True):
            return "已关闭"
        if enabled("SOPHNET_NOTIFY_ONLY_FAIL") and summary["status"] == "success":
            return "仅失败通知，本次跳过"
    if dry:
        return "断网预演，已模拟通知"

    # 调用后出现异常或超时也不切换渠道，避免同一汇总被重复发送。
    delivery_failed = "通知发送失败，保留业务退出码"
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with redirect_stdout(sink), redirect_stderr(sink):
            sender = getattr(globals().get("QLAPI"), "systemNotify", None)
            if callable(sender):
                try:
                    result = sender(TITLE, body)
                    if inspect.isawaitable(result):
                        result = asyncio.run(result)
                    return delivery_failed if result is False else "已发送"
                except (Exception, SystemExit):
                    return delivery_failed
    for command in notification_commands(body):
        try:
            result = subprocess.run(command, timeout=30, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, check=False)
        except OSError:
            continue
        except subprocess.TimeoutExpired:
            return delivery_failed
        if result.returncode == 0:
            return "已发送"
        if result.returncode != 2:
            return delivery_failed
    return "通知不可用，保留业务退出码"


def main():
    started = time.monotonic()
    dry = enabled("SOPHNET_DRY_RUN")
    debug = enabled("SOPHNET_DEBUG")
    interact = enabled("SOPHNET_INTERACT")
    tokens = [line.strip() for line in os.getenv("SOPHNET_REFRESH_TOKEN", "").splitlines() if line.strip()]
    log("=" * 60)
    log(f"{TITLE}　🚀 开始时间 {datetime.now():%Y-%m-%d %H:%M:%S}")
    log(f"运行模式 {'断网预演' if dry else '正式执行'}，账号数 {len(tokens)}")
    results = []
    configuration_error = False
    try:
        timeout = int(os.getenv("SOPHNET_TIMEOUT") or "30")
        if not 1 <= timeout <= 300:
            raise ValueError
        proxy = os.getenv("SOPHNET_PROXY", "").strip()
        if proxy:
            parsed = urllib.parse.urlsplit(proxy)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError
            if parsed.port == 0:
                raise ValueError
        if not tokens:
            raise ValueError
    except ValueError:
        configuration_error = True
        log("❌ 配置错误，请检查 SOPHNET_REFRESH_TOKEN、SOPHNET_TIMEOUT 和 SOPHNET_PROXY 的格式")
    if not configuration_error:
        for index, token in enumerate(tokens, 1):
            results.append(run_account(token, index, len(tokens), timeout, proxy,
                                       debug, dry, interact))
            if index < len(tokens) and not dry:
                time.sleep(1)
    success = sum(result["success"] for result in results)
    skipped = sum(result["status"] == "skipped" for result in results)
    failed = len(tokens) - success - skipped
    status = ("configuration-error" if configuration_error else
              "partial-failure" if failed and success else "failure" if failed else
              "dry-run" if dry else "success")
    exit_code = 1 if configuration_error or failed else 0
    details = {name: {outcome: sum(result["stages"][name]["status"] == outcome for result in results)
                      for outcome in OUTCOMES} for name in TASK_NAMES}
    summary = {"task": TITLE, "mode": "dry-run" if dry else "live", "status": status,
               "accounts": len(tokens), "success": success, "skipped": skipped, "failed": failed,
               "task_details": details,
               "results": results, "exitCode": exit_code}
    body = notification_body(summary)
    footer, _ = random_text(dry_run=dry, timeout=3.0)
    try:
        summary["notification"] = notify(summary, body + "\n" + footer, dry)
    except Exception:
        summary["notification"] = "通知失败，保留业务退出码"
    summary["elapsedSeconds"] = round(time.monotonic() - started, 3)
    summary["finishedAt"] = datetime.now().isoformat(timespec="seconds")
    log("-" * 60)
    log(f"任务统计　账号总数 {len(tokens)}，成功 {success}，跳过 {skipped}，失败 {failed}")
    for name, counts in details.items():
        breakdown = "，".join(f"{label} {counts[key]}" for key, (_, label) in OUTCOMES.items())
        log(f"{name}　{breakdown}")
    for key, label in (("total", "总任务"), ("success", "成功"), ("alreadyComplete", "已完成"),
                       ("skipped", "跳过"), ("failed", "失败"), ("warning", "警告")):
        log(f"子任务统计　{label} {sum(item['steps'][key] for item in results)}")
    log(f"通知状态　{summary['notification']}")
    log(f"总耗时 {summary['elapsedSeconds']:.2f} 秒，完成时间 {summary['finishedAt']}，最终状态 {status}")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    sys.exit(main())
