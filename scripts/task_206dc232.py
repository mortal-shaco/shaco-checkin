#!/usr/bin/env python3
# name: 天翼云盘签到
# cron: 40 9 * * *
# SPDX-License-Identifier: GPL-3.0
# 基于 xuxiaobo4510/TYYWPSIGN 的 checkin.py
# https://github.com/xuxiaobo4510/TYYWPSIGN/tree/90b3376c7b3ab0905534ced13236f502a440813a
# qinglong-notification-tasks: 登录, 签到, 签到抽奖, 相册备份抽奖

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from datetime import datetime
from html.parser import HTMLParser
import importlib
import importlib.util
import inspect
import io
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urljoin, urlsplit


TITLE = "天翼云盘签到"
TASKS = ("登录", "签到", "签到抽奖", "相册备份抽奖")
STATES = {
    "success": "✅ 成功",
    "already_complete": "☑️ 已完成",
    "skipped": "⏭️ 跳过",
    "failed": "❌ 失败",
}
ON = {"1", "true", "yes", "on"}
OFF = {"0", "false", "no", "off"}
LOGIN_PAGE = "https://cloud.189.cn/udb/udb_login.jsp"
LOGIN_API = "https://open.e.189.cn/api/logbox/oauth2/loginSubmit.do"
SIGN_API = "https://api.cloud.189.cn/mkt/userSign.action"
DRAW_API = "https://m.cloud.189.cn/v2/drawPrizeMarketDetails.action"
TRUSTED_HOSTS = {"cloud.189.cn", "open.e.189.cn", "api.cloud.189.cn", "m.cloud.189.cn"}
APP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 5.1.1; SM-G930K Build/NRD90M; wv) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/74.0.3729.136 "
        "Mobile Safari/537.36 Ecloud/8.6.3 Android/22 clientModel/SM-G930K "
        "clientChannelId/qq proVersion/1.0.6"
    ),
    "Referer": "https://m.cloud.189.cn/zhuanti/2016/sign/index.jsp?albumBackupOpened=1",
}
LOGIN_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:74.0) Gecko/20100101 Firefox/76.0",
    "Referer": "https://open.e.189.cn/",
}


class TaskError(Exception):
    """日志可安全显示的固定错误消息。"""


class LoginFields(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            fields = dict(attrs)
            for name in (fields.get("id"), fields.get("name")):
                if name in {"captchaToken", "j_rsaKey", "lt", "returnUrl", "paramId"}:
                    self.values[name] = fields.get("value")


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def trusted_url(base, target):
    if not isinstance(target, str) or not target or re.search(r"[\s\\\x00-\x1f\x7f]", target):
        raise TaskError("登录链接缺失或格式无效")
    try:
        url = urljoin(base, target)
        parts = urlsplit(url)
        if (parts.scheme == "https" and parts.hostname in TRUSTED_HOSTS
                and parts.port in (None, 443) and parts.username is None and parts.password is None):
            return url
    except ValueError:
        pass
    raise TaskError("已拒绝访问未经许可的登录或跳转地址")


class CloudAccount:
    def __init__(self, session, requests, rsa, password):
        self.session = session
        self.requests = requests
        self.rsa = rsa
        self.private_values = [password]

    def request(self, method, url, *, follow=False, **kwargs):
        for _ in range(6):
            trusted_url(url, url)
            try:
                response = self.session.request(
                    method, url, timeout=(5, 15), allow_redirects=False, **kwargs
                )
            except self.requests.exceptions.Timeout:
                raise TaskError("请求超时") from None
            except self.requests.exceptions.RequestException:
                raise TaskError("网络连接失败") from None
            if 200 <= response.status_code < 300:
                return response
            if follow and response.status_code in {301, 302, 303, 307, 308}:
                url = trusted_url(response.url, response.headers.get("Location"))
                kwargs.pop("params", None)
                continue
            if 300 <= response.status_code < 400:
                raise TaskError("业务接口返回了意外跳转")
            raise TaskError(f"接口返回 HTTP {response.status_code}")
        raise TaskError("登录跳转次数超限")

    def read_json(self, response):
        try:
            data = response.json()
        except ValueError:
            raise TaskError("接口响应格式异常") from None
        if not isinstance(data, dict):
            raise TaskError("接口响应格式异常")
        self.private_values.extend(
            value for name, value in data.items()
            if isinstance(value, str) and re.search(
                r"cookie|token|session|password|signature|device", name, re.IGNORECASE
            )
        )
        return data

    def safe_display(self, value):
        if (not isinstance(value, str) or not value.strip() or len(value) > 120
                or any(unicodedata.category(char).startswith("C") or char in "\u2028\u2029" for char in value)
                or re.search(r"1[3-9](?:[ -]?\d){9}", value)):
            return None
        private_values = self.private_values + [cookie.value for cookie in self.session.cookies]
        if any(secret and (value == secret or (len(secret) >= 4 and secret in value))
               for secret in private_values):
            return None
        return value

    def show_identity(self, data):
        for field in ("nickname", "nickName", "displayName", "username", "userName", "publicUid", "publicUID"):
            value = data.get(field)
            if field in {"publicUid", "publicUID"} and type(value) is int:
                value = str(value)
            identity = self.safe_display(value)
            if identity:
                log(f"    官方账号标识 {identity}")
                return

    def login(self, username, password):
        page = self.request("GET", LOGIN_PAGE, follow=True, params={"pageId": 1, "redirectURL": "/main.action"})
        fields = LoginFields()
        fields.feed(page.text)
        for name in ("lt", "returnUrl", "paramId"):
            if not fields.values.get(name):
                match = re.search(rf"""\b{re.escape(name)}\s*=\s*(['"])(.*?)\1""", page.text)
                if match:
                    fields.values[name] = match[2]
        if not all(fields.values.get(name) for name in ("captchaToken", "j_rsaKey", "lt", "returnUrl", "paramId")):
            raise TaskError("登录页缺少必要参数，可能需要官网验证或接口已变化")
        trusted_url(page.url, fields.values["returnUrl"])
        log("    已取得登录页参数")
        pem = "-----BEGIN PUBLIC KEY-----\n{}\n-----END PUBLIC KEY-----".format(fields.values["j_rsaKey"])
        try:
            key = self.rsa.PublicKey.load_pkcs1_openssl_pem(pem.encode())
            encrypted_user = "{RSA}" + self.rsa.encrypt(username.encode(), key).hex()
            encrypted_password = "{RSA}" + self.rsa.encrypt(password.encode(), key).hex()
        except (ValueError, TypeError, OverflowError):
            raise TaskError("登录公钥无效或凭据超出加密长度") from None
        self.private_values.extend((
            fields.values["captchaToken"], fields.values["lt"], fields.values["paramId"],
            encrypted_user, encrypted_password,
        ))
        response = self.request(
            "POST", LOGIN_API, headers={**LOGIN_HEADERS, "lt": fields.values["lt"]},
            data={
                "appKey": "cloud", "accountType": "01", "userName": encrypted_user,
                "password": encrypted_password, "validateCode": "", "mailSuffix": "@189.cn",
                **{name: fields.values[name] for name in ("captchaToken", "returnUrl", "paramId")},
            },
        )
        data = self.read_json(response)
        result = data.get("result")
        if not ((type(result) is int and result == 0) or result == "0"):
            raise TaskError("登录未获确认，请到官网核对凭据及验证要求")
        log("    登录接口已接受凭据，正在建立会话")
        self.request("GET", trusted_url(response.url, data.get("toUrl")), follow=True)
        self.show_identity(data)
        return "success", "官方接口确认登录"

    def sign(self):
        data = self.read_json(self.request("GET", SIGN_API, headers=APP_HEADERS, params={
            "rand": round(time.time() * 1000), "clientType": "TELEANDROID",
            "version": "8.6.3", "model": "SM-G930K",
        }))
        is_signed = data.get("isSign")
        bonus = data.get("netdiskBonus")
        if isinstance(bonus, str) and re.fullmatch(r"[0-9]{1,10}", bonus):
            bonus = int(bonus)
        if "errorCode" in data or type(bonus) is not int or not 0 <= bonus < 10**10:
            raise TaskError("签到接口未确认签到及空间奖励")
        if is_signed is True or is_signed == "true":
            outcome = "already_complete", f"已经签到过了，签到获得{bonus}M空间"
        elif is_signed is False or is_signed == "false":
            outcome = "success", f"未签到，签到获得{bonus}M空间"
        else:
            raise TaskError("签到接口返回未知签到状态")
        self.show_identity(data)
        return outcome

    def draw(self, task_id):
        data = self.read_json(self.request("GET", DRAW_API, headers=APP_HEADERS, params={
            "taskId": task_id, "activityId": "ACT_SIGNIN",
        }))
        description = data.get("description")
        if "errorCode" in data or not isinstance(description, str) or not description.strip():
            raise TaskError("抽奖未获确认，请到官网核对活动资格和剩余机会")
        self.show_identity(data)
        prize = self.safe_display(description)
        if prize and re.fullmatch(r"[\u3400-\u9fff0-9 .+%×（）：·-]+|"
                                  r"[\u3400-\u9fff0-9 .+%×（）：·-]*(?:[KMGTP]i?B?)[\u3400-\u9fff0-9 .+%×（）：·-]*",
                                  prize, flags=re.IGNORECASE):
            return "success", f"抽奖结果 {prize}"
        return "success", "官方接口已确认抽奖奖励"


def notify(body, dry_run):
    # 上架打包时将 auto 或脚本选择列表解析为开关，未上架会强制关闭。
    if dry_run:
        return "预演已跳过"
    if os.getenv("QINGLONG_NOTIFY", "auto").strip().lower() not in ON:
        return "未启用"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            api = globals().get("QLAPI")
            send = getattr(api, "systemNotify", None)
            for module in ("QLAPI", "qinglong"):
                if callable(send):
                    break
                try:
                    api = importlib.import_module(module)
                except ImportError:
                    continue
                send = getattr(getattr(api, "QLAPI", api), "systemNotify", None)
            if not callable(send):
                try:
                    send = getattr(importlib.import_module("notify"), "send", None)
                except ImportError:
                    pass
            if not callable(send):
                directory = os.getenv("QINGLONG_NOTIFY_DIR")
                locations = [Path(directory)] if directory else []
                locations.extend((Path("/ql/data/scripts"), Path("/ql/scripts")))
                for location in locations:
                    path = location / "notify.py"
                    if path.is_file():
                        spec = importlib.util.spec_from_file_location("_ty189_panel_notify", path)
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        send = getattr(module, "send", None)
                        if callable(send):
                            break
            if not callable(send):
                return "⚠️ 未找到可用的青龙通知接口"
            result = send(TITLE, body)
            if inspect.isawaitable(result):
                result = asyncio.run(result)
            if result is False:
                return "⚠️ 通知接口返回失败"
    except Exception:
        return "⚠️ 通知调用失败"
    return "已调用青龙通知接口"


def counts(outcomes):
    return {state: outcomes.count(state) for state in STATES}


def count_text(stats):
    return (f"成功 {stats['success']}，已完成 {stats['already_complete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failed']}")


def run_account(index, line, dry_run, draw_enabled):
    start = time.monotonic()
    log(f"账号 {index} 开始")
    username, delimiter, password = line.partition(":")
    username = username.strip()
    valid = bool(username and delimiter and password.strip())
    outcomes = {}

    def stage(name, action):
        stage_start = time.monotonic()
        log(f"  [{len(outcomes) + 1}/{len(TASKS)}] {name} 开始")
        try:
            state, detail = action()
        except TaskError as error:
            state, detail = "failed", str(error)
        except Exception:
            state, detail = "failed", "处理接口响应或执行请求时发生异常"
        outcomes[name] = {"status": state, "result": detail}
        log(f"    {STATES[state]} · {detail} · {time.monotonic() - stage_start:.2f} 秒")

    with ExitStack() as resources:
        client = None

        def authenticate():
            nonlocal client
            if not valid:
                return "failed", "凭据格式无效，需要账号和密码"
            if dry_run:
                return "skipped", "凭据格式校验通过，预演未请求"
            try:
                import requests
                import rsa
            except ImportError:
                return "failed", "缺少依赖，请在青龙安装 Python 依赖 requests 和 rsa"
            session = resources.enter_context(requests.Session())
            session.trust_env = False
            client = CloudAccount(session, requests, rsa, password)
            return client.login(username, password)

        stage("登录", authenticate)

        def action(enabled, requested, dependency):
            if dependency["status"] == "failed" or (not dry_run and dependency["status"] == "skipped"):
                return "skipped", "前置任务未确认"
            if not enabled:
                return "skipped", "未开启抽奖"
            if dry_run:
                return "skipped", "预演未请求"
            return requested()

        stage("签到", lambda: action(True, lambda: client.sign(), outcomes["登录"]))
        for name, enabled, task_id in zip(TASKS[2:], draw_enabled, ("TASK_SIGNIN", "TASK_SIGNIN_PHOTOS")):
            stage(name, lambda: action(enabled, lambda: client.draw(task_id), outcomes["签到"]))

    stats = counts([outcome["status"] for outcome in outcomes.values()])
    state = "failed" if stats["failed"] else "skipped" if dry_run else "success"
    log(f"账号 {index} 结束 · 共 {len(TASKS)} 项，{count_text(stats)} · {time.monotonic() - start:.2f} 秒")
    return {"account": index, "status": state, "tasks": outcomes}


def main():
    started = datetime.now()
    start = time.monotonic()
    dry_value = os.getenv("TY189_DRY_RUN", "0").strip().lower()
    draw_values = (
        os.getenv("TY189_SIGN_DRAW", "0").strip().lower(),
        os.getenv("TY189_PHOTO_DRAW", "0").strip().lower(),
    )
    dry_run = dry_value not in OFF
    lines = [line for line in os.getenv("TY189_ACCOUNTS", "").split("\n") if line.strip()]
    problems = []
    if not lines:
        problems.append("缺少 TY189_ACCOUNTS")
    if dry_value not in (ON | OFF):
        problems.append("TY189_DRY_RUN 的开关值无效")
    for name, value in zip(("TY189_SIGN_DRAW", "TY189_PHOTO_DRAW"), draw_values):
        if value not in (ON | OFF):
            problems.append(f"{name} 的开关值无效")
    log(f"========== {TITLE} ==========")
    log(f"开始时间 {started:%Y-%m-%d %H:%M:%S} · {'离线预演' if dry_run else '真实运行'} · 账号数 {len(lines)}")
    results = []
    for problem in problems:
        log(f"❌ 配置错误 · {problem}")
    if not problems:
        draw_enabled = tuple(value in ON for value in draw_values)
        for index, line in enumerate(lines, 1):
            results.append(run_account(index, line.removesuffix("\r"), dry_run, draw_enabled))

    account_stats = counts([item["status"] for item in results])
    account_stats["skipped"] += len(lines) - len(results)
    details = {name: counts([item["tasks"][name]["status"] for item in results]) for name in TASKS}
    status = "success"
    final = "业务验证通过"
    if problems:
        status, final = "configuration-error", "配置错误"
    elif account_stats["failed"]:
        status = "partial-failure" if len(results) > account_stats["failed"] else "failure"
        final = "部分账号失败" if status == "partial-failure" else "任务失败"
    elif dry_run:
        status, final = "dry-run", "离线预演校验通过"
    summary_lines = [f"账号共 {len(lines)} 个，{count_text(account_stats)}"]
    summary_lines.extend(f"{name} · {count_text(details[name])}" for name in TASKS)
    summary_lines.extend(f"账号 {item['account']} · " + "，".join(
        f"{name} {outcome['result']}" for name, outcome in item["tasks"].items()
    ) for item in results)
    summary_lines.extend(problems)
    log("----------------------------------------")
    for entry in summary_lines:
        log(entry)
    notification = notify("\n".join([*summary_lines, final]), dry_run)
    log(f"完成时间 {datetime.now():%Y-%m-%d %H:%M:%S} · 总耗时 {time.monotonic() - start:.2f} 秒")
    log(f"通知 {notification} · 最终状态 {final}")
    print("TASK_SUMMARY=" + json.dumps({
        "mode": "dry-run" if dry_run else "live", "status": status,
        "accounts": {"total": len(lines), **account_stats}, "task_details": details,
        "account_results": results, "configuration_errors": problems, "notification": notification,
    }, ensure_ascii=False, separators=(",", ":")))
    return int(bool(problems or account_stats["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
