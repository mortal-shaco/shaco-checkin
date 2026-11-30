#!/usr/bin/env python3
# name: New API 多站点每日签到
# cron: 23 11 * * *
# SPDX-License-Identifier: MIT
# 上游：alone8198/stunning-potato，checkin.py
# 上游提交：20269052c32eb1ea68ba12a6e985363bf4ecb425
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
"""按行读取 New API 账号配置，通过站点接口进行每日签到。"""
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
        _ql_notify_identities = ('c8d41d2566a32c77', 'scripts/task_c8d41d25.py', 'task_c8d41d25.py', 'task_c8d41d25')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end

import datetime
import fnmatch
import http.client
import http.cookiejar
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field


TITLE = "New API 多站点每日签到"
CATALOG_ID = "c8d41d2566a32c77"
ACCOUNT_ENV = "NEWAPI_ACCOUNTS"
LEGACY_ENV = ("NEWAPI_URLS", "NEWAPI_USERNAMES", "NEWAPI_PASSWORDS")
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
HTTP_TIMEOUT = 12
MAX_RESPONSE_BYTES = 256 * 1024
# 识别包含可拨打号码的显示字段，包括常见的国际号码写法。
PHONE = re.compile(r"(?<!\d)1[3-9][0-9]{9}(?!\d)|(?<!\w)\+?[0-9](?:[ .()\-]*[0-9]){6,14}(?!\w)")


class TaskError(Exception):
    """仅携带脚本内置的脱敏错误说明。"""


@dataclass(frozen=True)
class Account:
    site: str = field(repr=False)
    username: str = field(repr=False)
    password: str = field(repr=False)


def timestamp():
    return datetime.datetime.now().astimezone().isoformat(sep=" ", timespec="seconds")


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def validate_account(site, username, password):
    if not site or not username or not password:
        raise TaskError("站点地址、用户名和密码均为必填项")
    try:
        parsed = urllib.parse.urlsplit(site)
        hostname, port = parsed.hostname, parsed.port
        site.encode("ascii")
    except (ValueError, UnicodeError):
        raise TaskError("站点地址格式无效") from None
    if (
        parsed.scheme != "https"
        or not hostname
        or port == 0
        or parsed.username is not None
        or parsed.password is not None
        or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in site)
        or any(char in site for char in ("?", "#", "\\"))
    ):
        raise TaskError("请配置站点首页的 HTTPS 地址，可包含端口和部署路径")
    return Account(site.rstrip("/"), username, password)


def parse_accounts(env):
    rows = []
    canonical = env.get(ACCOUNT_ENV, "")
    if canonical.strip():
        for line in canonical.split("\n"):
            line = line.removesuffix("\r")
            if line.strip():
                site, site_separator, credentials = line.partition("|")
                username, credential_separator, password = credentials.partition("|")
                if site_separator and credential_separator:
                    rows.append((site.strip(), username.strip(), password))
                else:
                    rows.append(("", "", ""))
        return rows

    # 保持旧变量按物理行配对，空字段不会把之后的密码移给另一个账号。
    columns = (env.get(name, "").splitlines() for name in LEGACY_ENV)
    return [
        row
        for values in itertools.zip_longest(*columns, fillvalue="")
        if any(row := tuple(value.strip() for value in values))
    ]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class NewApi:
    def __init__(self, account):
        self.account = account
        self.user_id = None
        self.cookies = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self.cookies),
            NoRedirect(),
        )

    def request_json(self, method, path, data=None):
        headers = {"Accept": "application/json", "User-Agent": "Qinglong-NewAPI-Checkin/1.0"}
        if self.user_id is not None:
            headers["New-Api-User"] = str(self.user_id)
        body = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(data).encode("utf-8")
        request = urllib.request.Request(self.account.site + path, body, headers, method=method)
        try:
            with self.opener.open(request, timeout=HTTP_TIMEOUT) as response:
                if not 200 <= response.status < 300:
                    raise TaskError(f"接口返回 HTTP {response.status}")
                payload = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            exc.close()
            raise TaskError(f"接口返回 HTTP {exc.code}") from None
        except TimeoutError:
            raise TaskError("接口请求超时") from None
        except (OSError, ValueError, http.client.HTTPException):
            raise TaskError("站点连接或响应读取失败") from None

        if len(payload) > MAX_RESPONSE_BYTES:
            raise TaskError("接口响应超过大小限制")
        try:
            result = json.loads(payload)
        except (UnicodeError, ValueError, RecursionError):
            raise TaskError("接口响应不是有效的 JSON") from None
        if not isinstance(result, dict):
            raise TaskError("接口响应结构不符合预期")
        return result

    def login(self):
        result = self.request_json(
            "POST",
            "/api/user/login",
            {"username": self.account.username, "password": self.account.password},
        )
        if result.get("success") is not True:
            raise TaskError("登录未获业务确认，请在站点核对凭据及登录限制")
        user = result.get("data")
        if not isinstance(user, dict):
            raise TaskError("登录响应缺少账号数据")
        if user.get("require_2fa") is True:
            raise TaskError("站点要求交互式二次验证")
        user_id = user.get("id")
        if type(user_id) is not int or user_id <= 0 or not self.cookies:
            raise TaskError("登录响应缺少有效的账号编号或会话")
        self.user_id = user_id
        return self.display_identity(user)

    def display_identity(self, user):
        for key in ("display_name", "nickname", "username"):
            identity = user.get(key)
            if (
                isinstance(identity, str)
                and identity.strip()
                and not PHONE.search(identity)
                and not any(unicodedata.category(char).startswith("C") for char in identity)
                and "\u2028" not in identity
                and "\u2029" not in identity
                and all(cookie.value not in identity for cookie in self.cookies if cookie.value)
                and self.account.password not in identity
                and self.account.site not in identity
            ):
                return identity
        uid = str(self.user_id)
        return f"UID {uid}" if uid != self.account.password else None

    def checkin_status(self):
        result = self.request_json("GET", "/api/user/checkin")
        if result.get("success") is not True:
            raise TaskError("签到状态未获业务确认，请核对站点每日签到功能")
        data = result.get("data")
        checked_in = data.get("checked_in_today") if isinstance(data, dict) else None
        if type(checked_in) is not bool:
            raise TaskError("签到响应缺少今日状态")
        return checked_in

    def checkin(self):
        result = self.request_json("POST", "/api/user/checkin")
        if result.get("success") is True:
            return "success"
        # 其他任务可能已在读取状态后完成签到，只用服务端状态确认。
        if result.get("success") is False and self.checkin_status():
            return "alreadyComplete"
        raise TaskError("签到未获业务确认")


def run_account(index, row, dry_run):
    prefix = f"账号 {index}"
    started = time.monotonic()
    stage, name = 1, "校验配置"
    stage_started = started
    log(f"【{prefix}】阶段 {stage} {name}")
    try:
        account = validate_account(*row)
        log(f"【{prefix}】✅ 配置校验通过，耗时 {time.monotonic() - stage_started:.2f} 秒")
        if dry_run:
            stage, name, stage_started = 2, "预演登录与签到", time.monotonic()
            log(f"【{prefix}】阶段 {stage} {name}")
            log(f"【{prefix}】⏭️ 登录、状态查询和签到均未执行，耗时 {time.monotonic() - stage_started:.2f} 秒")
            return "skipped", time.monotonic() - started

        stage, name, stage_started = 2, "登录", time.monotonic()
        log(f"【{prefix}】阶段 {stage} {name}")
        client = NewApi(account)
        identity = client.login()
        identity_label = f"，账号 {identity}" if identity else ""
        log(f"【{prefix}】✅ 登录已确认{identity_label}，耗时 {time.monotonic() - stage_started:.2f} 秒")

        stage, name, stage_started = 3, "查询今日签到状态", time.monotonic()
        log(f"【{prefix}】阶段 {stage} {name}")
        if client.checkin_status():
            log(f"【{prefix}】☑️ 今日已签到，耗时 {time.monotonic() - stage_started:.2f} 秒")
            return "alreadyComplete", time.monotonic() - started
        log(f"【{prefix}】✅ 今日尚未签到，耗时 {time.monotonic() - stage_started:.2f} 秒")

        stage, name, stage_started = 4, "提交每日签到", time.monotonic()
        log(f"【{prefix}】阶段 {stage} {name}")
        outcome = client.checkin()
        detail = "✅ 签到成功，已获业务确认" if outcome == "success" else "☑️ 已确认今日已签到"
        log(f"【{prefix}】{detail}，耗时 {time.monotonic() - stage_started:.2f} 秒")
        return outcome, time.monotonic() - started
    except TaskError as exc:
        log(f"【{prefix}】❌ 阶段 {stage} {name}失败，{exc}，耗时 {time.monotonic() - stage_started:.2f} 秒")
        outcome = "configurationError" if stage == 1 else "failure"
        return outcome, time.monotonic() - started
    except Exception:
        log(f"【{prefix}】❌ 阶段 {stage} {name}异常，耗时 {time.monotonic() - stage_started:.2f} 秒")
        return "failure", time.monotonic() - started


def notify_selected(env):
    switch = env.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in FALSE_VALUES:
        return False
    if switch in TRUE_VALUES:
        return True
    selectors = re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "").strip())
    path = Path(__file__).resolve()
    relative = path.name
    if "scripts" in path.parts:
        index = path.parts.index("scripts")
        relative = "/".join(path.parts[index + 1 :])
    return any(
        selector in {CATALOG_ID, relative} or fnmatch.fnmatchcase(path.name, selector)
        for selector in selectors
        if selector
    )


# 使用子进程隔离通知器的日志、异常和超时。
PYTHON_NOTIFIER = """
import importlib.util
import sys

mode, target, title, message = sys.argv[1:]
if mode == "module":
    sys.path.insert(0, target)
    try:
        import notify
    except ModuleNotFoundError as exc:
        if exc.name == "notify":
            raise SystemExit(20)
        raise
else:
    from pathlib import Path
    sys.path.insert(0, str(Path(target).parent))
    spec = importlib.util.spec_from_file_location("notify", target)
    notify = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notify)
send = getattr(notify, "send", None)
if not callable(send):
    raise SystemExit(20)
if send(title, message) is False:
    raise SystemExit(1)
"""
JAVASCRIPT_NOTIFIER = """
const [path, title, message] = process.argv.slice(1);
(async () => {
  const {sendNotify} = require(path);
  if (typeof sendNotify !== "function") { process.exitCode = 20; return; }
  if (await sendNotify(title, message) === false) process.exitCode = 1;
})().catch(() => { process.exitCode = 1; });
"""


def notification(env, dry_run, message):
    if not notify_selected(env):
        return "disabled"
    if dry_run:
        return "dry-run-skipped"
    directories = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    configured = env.get("QINGLONG_NOTIFY_DIR", "").strip()
    if configured:
        directories.insert(0, Path(configured).absolute())

    child_env = env.copy()
    for name in (ACCOUNT_ENV, *LEGACY_ENV):
        child_env.pop(name, None)
    token = child_env.pop("TELEGRAM_TOKEN", "")
    chat_id = child_env.pop("TELEGRAM_CHAT_ID", "")
    if token and chat_id and not (child_env.get("TG_BOT_TOKEN") or child_env.get("TG_USER_ID")):
        child_env["TG_BOT_TOKEN"] = token
        child_env["TG_USER_ID"] = chat_id

    commands = [[sys.executable, "-c", PYTHON_NOTIFIER, "module", str(Path(__file__).resolve().parent)]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-c", PYTHON_NOTIFIER, "path", str(path)])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JAVASCRIPT_NOTIFIER, str(path)])
    for command in commands:
        try:
            result = subprocess.run(
                [*command, TITLE, message],
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=False,
            )
        except FileNotFoundError:
            continue
        except (OSError, subprocess.TimeoutExpired):
            return "failure"
        if result.returncode == 0:
            return "sent"
        if result.returncode != 20:
            return "failure"
    return "unavailable"


def write_github_output(env, success, total):
    path = env.get("GITHUB_OUTPUT")
    if path:
        try:
            with open(path, "a", encoding="utf-8") as output:
                output.write(f"checkin_result={success}/{total}\n")
        except (OSError, ValueError):
            log("⚠️ GitHub Actions 汇总写入失败")


def main():
    env = os.environ.copy()
    started, start_time = time.monotonic(), timestamp()
    dry_run = env.get("NEWAPI_DRY_RUN", "").strip().lower() in TRUE_VALUES
    rows = parse_accounts(env)
    total = len(rows)

    print("=" * 60)
    print(TITLE)
    log(f"开始时间 {start_time}，模式 {'断网预演' if dry_run else '正式执行'}，账号数 {total}")
    if not rows:
        log("❌ 阶段 1 校验配置失败，请配置 NEWAPI_ACCOUNTS 或完整的旧版账号变量")
    counts = dict.fromkeys(("success", "alreadyComplete", "skipped", "failure", "configurationError"), 0)
    for index, row in enumerate(rows, 1):
        outcome, elapsed = run_account(index, row, dry_run)
        counts[outcome] += 1
        log(
            f"【账号 {index}】总任务 1，成功 {int(outcome == 'success')}，"
            f"已完成 {int(outcome == 'alreadyComplete')}，跳过 {int(outcome == 'skipped')}，"
            f"失败 {int(outcome in ('failure', 'configurationError'))}，耗时 {elapsed:.2f} 秒"
        )

    verified = counts["success"] + counts["alreadyComplete"]
    failed = counts["failure"] + counts["configurationError"]
    acceptable = verified + counts["skipped"]
    if not total or counts["configurationError"] == total:
        status, label = "configuration-error", "配置错误"
    elif failed and acceptable:
        status, label = "partial-failure", "部分失败"
    elif failed:
        status, label = "failure", "失败"
    elif dry_run:
        status, label = "dry-run", "预演通过"
    else:
        status, label = "success", "成功"
    exit_code = int(not total or bool(failed))
    success_accounts = acceptable
    account_summary = f"账号总数 {total}，成功 {success_accounts}，失败 {failed}"
    task_summary = (
        f"子任务总数 {total}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
        f"跳过 {counts['skipped']}，失败 {failed}"
    )
    if not dry_run:
        write_github_output(env, verified, total)
    try:
        notify_status = notification(env, dry_run, f"{label}。{account_summary}。{task_summary}。")
    except Exception:
        notify_status = "failure"
    notify_label = {
        "disabled": "未启用", "dry-run-skipped": "断网预演跳过发送", "sent": "已发送",
        "failure": "发送失败", "unavailable": "未找到可用的青龙通知器",
    }[notify_status]
    finished, duration = timestamp(), round(time.monotonic() - started, 2)
    print("-" * 60)
    log(account_summary + ("（成功表示配置通过）" if dry_run else ""))
    log(task_summary)
    log(f"总耗时 {duration:.2f} 秒，通知状态 {notify_label}")
    log(f"完成时间 {finished}，最终状态 {label}")
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live",
        "total": total, "success": success_accounts, "failure": failed,
        "tasks": {
            "total": total, "success": counts["success"], "alreadyComplete": counts["alreadyComplete"],
            "skipped": counts["skipped"], "failure": failed,
        },
        "notification": notify_status, "durationSeconds": duration,
        "startTime": start_time, "finishTime": finished, "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
