# -*- coding: utf-8 -*-
# name: 易班打卡
# cron: 29 11 * * *
# SPDX-License-Identifier: Apache-2.0
# https://www.apache.org/licenses/LICENSE-2.0
# 上游：CHENCHENISPIG/yiban-auto，易班打卡.py
# https://github.com/CHENCHENISPIG/yiban-auto/blob/e2d66b7bc276c18575ba7e2e9f47ef807b318f92/易班打卡.py

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import base64
import builtins
import contextlib
import datetime as dt
import fnmatch
import hashlib
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, ProxyHandler, Request, build_opener
import uuid


NAME = "易班打卡"
CATALOG_ID = "ff3e1720b1236665"
BEIJING = dt.timezone(dt.timedelta(hours=8))
TIMEOUT = 20
MAX_RESPONSE_BYTES = 1024 * 1024
CSRF = "666666"
LOGIN_URL = "https://m.yiban.cn/api/v4/passport/login"
CERTIFY_URL = "https://f.yiban.cn/iapp/index"
AUTH_URL = "https://api.uyiban.com/base/c/auth/yiban"
LIST_URL = "https://api.uyiban.com/officeTask/client/index/uncompletedList"
DETAIL_URL = "https://api.uyiban.com/officeTask/client/index/detail"
SUBMIT_URL = "https://api.uyiban.com/workFlow/c/my/apply"
REQUEST_HEADERS = {"Origin": "https://c.uyiban.com", "User-Agent": "Yiban", "AppVersion": "5.0"}
LOGIN_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIICIjANBgkqhkiG9w0BAQEFAAOCAg8AMIICCgKCAgEA6aTDM8BhCS8O0wlx2KzA
Ajffez4G4A/QSnn1ZDuvLRbKBHm0vVBtBhD03QUnnHXvqigsOOwr4onUeNljegIC
XC9h5exLFidQVB58MBjItMA81YVlZKBY9zth1neHeRTWlFTCx+WasvbS0HuYpF8+
KPl7LJPjtI4XAAOLBntQGnPwCX2Ff/LgwqkZbOrHHkN444iLmViCXxNUDUMUR9bP
A9/I5kwfyZ/mM5m8+IPhSXZ0f2uw1WLov1P4aeKkaaKCf5eL3n7/2vgq7kw2qSmR
AGBZzW45PsjOEvygXFOy2n7AXL9nHogDiMdbe4aY2VT70sl0ccc4uvVOvVBMinOp
d2rEpX0/8YE0dRXxukrM7i+r6lWy1lSKbP+0tQxQHNa/Cjg5W3uU+W9YmNUFc1w/
7QT4SZrnRBEo++Xf9D3YNaOCFZXhy63IpY4eTQCJFQcXdnRbTXEdC3CtWNd7SV/h
mfJYekb3GEV+10xLOvpe/+tCTeCDpFDJP6UuzLXBBADL2oV3D56hYlOlscjBokNU
AYYlWgfwA91NjDsWW9mwapm/eLs4FNyH0JcMFTWH9dnl8B7PCUra/Lg/IVv6HkFE
uCL7hVXGMbw2BZuCIC2VG1ZQ6QD64X8g5zL+HDsusQDbEJV2ZtojalTIjpxMksbR
ZRsH+P3+NNOZOEwUdjJUAx8CAwEAAQ==
-----END PUBLIC KEY-----"""
LOGIN_DEVICE = "samsung:SM-G9750"
LOGIN_DEVICE_ID = "010045026872666"
REDIRECTS = (301, 302, 303, 307, 308)
STAT_KEYS = ("success", "alreadyComplete", "skipped", "failure")
TRUE_VALUES = ("1", "true", "yes", "on")
FALSE_VALUES = ("0", "false", "no", "off")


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
    """仅用于传递内置的脱敏错误消息。"""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_json(payload):
    try:
        return json.loads(payload)
    except (ValueError, UnicodeError, RecursionError):
        raise TaskError("无法解析 JSON") from None


def business_data(payload, expected_type):
    result = parse_json(payload)
    if not isinstance(result, dict):
        raise TaskError("业务响应结构不符合预期")
    if "code" in result and (type(result["code"]), result["code"]) not in ((int, 0), (str, "0")):
        raise TaskError("服务未确认业务成功")
    data = result.get("data")
    if not isinstance(data, expected_type):
        raise TaskError("业务响应缺少有效数据")
    return data


def identity_from(data, private_values):
    containers = [data, *(data.get(key) for key in ("user", "userInfo", "user_info"))]
    uid_keys = ("publicUid", "public_uid", "uid", "userid", "user_id", "userId")
    keys = ("nickname", "nickName", "usernick", "displayName", "display_name", "username", "userName", *uid_keys)
    for container in containers:
        if not isinstance(container, dict):
            continue
        for key in keys:
            value = container.get(key)
            if type(value) is int and key in uid_keys:
                value = str(value)
            if not isinstance(value, str) or not value.strip() or not value.isprintable():
                continue
            if re.search(r"(?:\d[ .()+-]*){7,}", value) and not (
                key in uid_keys and value.isdecimal() and not re.fullmatch(r"1[3-9]\d{9}", value)
            ):
                continue
            if any(secret and (value == secret or len(secret) >= 4 and secret in value)
                   for secret in private_values):
                continue
            return value
    return None


class YibanClient:
    def __init__(self):
        self.cookies = http.cookiejar.CookieJar()
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(self.cookies), NoRedirect())
        for host in ("m.yiban.cn", "f.yiban.cn", "api.uyiban.com"):
            self.set_cookie(host, "csrf_token", CSRF)
        self.private_values = [LOGIN_DEVICE, LOGIN_DEVICE_ID, CSRF]

    def set_cookie(self, host, name, value):
        self.cookies.set_cookie(http.cookiejar.Cookie(
            version=0, name=name, value=value, port=None, port_specified=False,
            domain=host, domain_specified=False, domain_initial_dot=False,
            path="/", path_specified=True, secure=True, expires=None, discard=True,
            comment=None, comment_url=None, rest={}, rfc2109=False,
        ))

    def request(self, url, params=None, form=None, *, verification_redirect=False, session_redirect=False):
        if params:
            url += "?" + urlencode(params)
        body = urlencode(form).encode("ascii") if form is not None else None
        request = Request(url, body, headers=REQUEST_HEADERS, method="POST" if form is not None else "GET")
        try:
            try:
                response = self.opener.open(request, timeout=TIMEOUT)
            except HTTPError as error:
                response = error
            with response:
                status = response.getcode()
                if verification_redirect and status in REDIRECTS:
                    return response.headers.get("Location", "")
                if session_redirect and status in REDIRECTS:
                    return b""
                if not 200 <= status < 300:
                    raise TaskError(f"HTTP 请求失败（状态 {status}）")
                if verification_redirect:
                    raise TaskError("校本化入口未返回认证跳转")
                payload = response.read(MAX_RESPONSE_BYTES + 1)
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise TaskError("服务响应超过大小上限")
                return payload
        except (TimeoutError, socket.timeout):
            raise TaskError("网络请求超时") from None
        except URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise TaskError("网络请求超时") from None
            raise TaskError("无法连接易班服务") from None
        except OSError:
            raise TaskError("无法读取易班服务响应") from None

    def login(self, username, password):
        from Crypto.Cipher import PKCS1_v1_5
        from Crypto.PublicKey import RSA

        cipher = PKCS1_v1_5.new(RSA.import_key(LOGIN_PUBLIC_KEY))
        try:
            encrypted = base64.b64encode(cipher.encrypt(password.encode("utf-8"))).decode("ascii")
        except (ValueError, UnicodeError):
            raise TaskError("密码无法按易班登录协议编码") from None
        signature = hashlib.md5(str(uuid.uuid4()).encode("ascii")).hexdigest()[:16]
        result = parse_json(self.request(LOGIN_URL, form={
            "device": LOGIN_DEVICE, "v": "5.0.8", "password": encrypted, "token": "",
            "mobile": username, "ct": 2, "identify": LOGIN_DEVICE_ID, "sversion": "22",
            "apn": "wifi", "app": "1", "authCode": "", "sig": signature,
        }))
        if not isinstance(result, dict) or type(result.get("response")) is not int or result["response"] != 100:
            raise TaskError("易班未确认登录成功，请核对账号状态和密码")
        data = result.get("data")
        token = data.get("access_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not re.fullmatch(r"[\x21\x23-\x2B\x2D-\x3A\x3C-\x5B\x5D-\x7E]+", token):
            raise TaskError("登录响应缺少有效会话凭据")
        self.set_cookie("f.yiban.cn", "loginToken", token)
        self.private_values.extend((username, password, encrypted, signature, token))
        return self.official_identity(data)

    def official_identity(self, data):
        cookie_values = [cookie.value for cookie in self.cookies if cookie.value]
        return identity_from(data, self.private_values + cookie_values)

    def certify(self):
        location = self.request(CERTIFY_URL, {"act": "iapp7463"}, verification_redirect=True)
        try:
            parts = urlsplit(location)
            verification = parse_qs(parts.query.replace("+", "%2B"), keep_blank_values=True).get("verify_request", [])
            fragment_query = parts.fragment.split("?", 1)[-1]
            verification += parse_qs(fragment_query.replace("+", "%2B"), keep_blank_values=True).get("verify_request", [])
        except ValueError:
            raise TaskError("校本化认证跳转格式无效") from None
        if len(verification) != 1 or not verification[0].strip():
            raise TaskError("校本化认证跳转缺少唯一凭据")
        self.private_values.append(verification[0])
        payload = self.request(AUTH_URL, {"verifyRequest": verification[0], "CSRF": CSRF}, session_redirect=True)
        result = parse_json(payload) if payload.strip() else {}
        if not isinstance(result, dict):
            raise TaskError("校本化认证响应格式无效")
        if "code" in result:
            if (type(result["code"]), result["code"]) not in ((int, 0), (str, "0")):
                raise TaskError("校本化服务未确认认证成功")
        elif not any(cookie.domain.lstrip(".") in ("api.uyiban.com", "uyiban.com")
                     and cookie.name != "csrf_token" and cookie.value and not cookie.is_expired()
                     for cookie in self.cookies):
            raise TaskError("校本化认证缺少可验证的会话")
        data = result.get("data")
        return self.official_identity(data) if isinstance(data, dict) else None

    def pending(self, today):
        result = self.request(LIST_URL, {
            "StartTime": (today - dt.timedelta(days=14)).isoformat(),
            "EndTime": today.isoformat() + " 23:59", "CSRF": CSRF,
        })
        items = business_data(result, list)
        task_ids = {}
        for item in items:
            if not isinstance(item, dict) or not valid_id(item.get("TaskId")):
                raise TaskError("待办列表含有无法识别的任务标识")
            task_ids.setdefault(str(item["TaskId"]), item["TaskId"])
        return task_ids

    def detail(self, task_id, workflow_id):
        detail = business_data(self.request(DETAIL_URL, {"TaskId": task_id, "CSRF": CSRF}), dict)
        if (not valid_id(detail.get("Id")) or str(detail["Id"]) != str(task_id)
                or not valid_id(detail.get("WFId")) or str(detail["WFId"]) != workflow_id
                or not all(isinstance(detail.get(key), str) for key in ("Title", "PubOrgName", "PubPersonName"))):
            raise TaskError("任务详情与指定任务或工作流不一致")
        return detail

    def submit(self, detail, plan, today):
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad

        now = dt.datetime.now(BEIJING)
        if now.date() != today:
            raise TaskError("北京时间日期已变更，已停止提交")
        extend = {"TaskId": detail["Id"], "title": "任务信息", "content": [
            {"label": "任务名称", "value": detail["Title"]},
            {"label": "发布机构", "value": detail["PubOrgName"]},
            {"label": "发布人", "value": detail["PubPersonName"]},
        ]}
        fields = {
            "c77d35b16fb22ec70a1f33c315141dbb": now.strftime("%Y-%m-%d %H:%M"),
            "2d4135d558f849e18a5dcc87b884cce5": plan["temperature"],
            "27a2a4cdf16a8c864daca54a00c4db03": plan["address"],
        }
        body = json.dumps({"WFId": detail["WFId"], "Extend": json.dumps(extend, ensure_ascii=False),
                           "Data": json.dumps(fields, ensure_ascii=False)}, ensure_ascii=False).encode("utf-8")
        # 上游表单协议要求使用固定兼容参数及两层 Base64 编码。
        cipher = AES.new(b"2knV5VGRTScU7pOq", AES.MODE_CBC, b"UmNWaNtM0PUdtFCs")
        encrypted = base64.b64encode(base64.b64encode(cipher.encrypt(pad(body, AES.block_size))))
        result = parse_json(self.request(SUBMIT_URL, {"CSRF": CSRF}, {"Str": encrypted}))
        if not isinstance(result, dict) or type(result.get("code")) is not int or result["code"] != 0:
            raise TaskError("服务未确认提交成功")


def valid_id(value):
    return type(value) is int or (isinstance(value, str) and bool(value.strip()) and value.isprintable())


def optional_switch(name):
    value = os.getenv(name, "").strip().lower()
    if not value or value in FALSE_VALUES:
        return False
    if value in TRUE_VALUES:
        return True
    raise TaskError(f"{name} 须填写 1 或 0")


def read_plans(today, account_lines):
    config = parse_json(os.getenv("YIBAN_CHECKIN_PLAN", ""))
    if not isinstance(config, dict) or config.get("date") != today.isoformat():
        raise TaskError("提交计划必须填写北京时间当天日期")
    plans = config.get("accounts")
    if not isinstance(plans, dict) or not plans:
        raise TaskError("提交计划缺少账号配置")
    configured_accounts = {line.partition("#")[0].strip() for line in account_lines if "#" in line}
    if not plans.keys() <= configured_accounts:
        raise TaskError("提交计划中有账号未配置在 YIBAN_ACCOUNTS")
    return plans


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise TaskError("账号提交计划格式无效")
    temperature = plan.get("temperature")
    if not isinstance(temperature, str) or not re.fullmatch(r"\d{2}(?:\.\d{1,2})?", temperature, re.ASCII):
        raise TaskError("账号提交计划须提供实际体温的数字字符串")
    address = plan.get("address")
    if not isinstance(address, dict) or not all(
        isinstance(address.get(key), str) and address[key].strip() for key in ("name", "location", "address")
    ):
        raise TaskError("账号提交计划缺少实际地址或经纬度")
    tasks = plan.get("tasks")
    if not isinstance(tasks, dict) or not tasks or not all(valid_id(key) and valid_id(value)
                                                           for key, value in tasks.items()):
        raise TaskError("账号提交计划须指定任务标识和对应工作流标识")
    return {"temperature": temperature, "address": {key: address[key] for key in ("name", "location", "address")},
            "tasks": {key: str(value) for key, value in tasks.items()}}


def timeline(message):
    print(f"[{dt.datetime.now(BEIJING):%H:%M:%S}] {message}")


@contextlib.contextmanager
def stage(label, number, title):
    started = time.monotonic()
    name = f"{label} · 阶段 {number} {title}"
    timeline(name)
    try:
        yield
    finally:
        timeline(f"{name} · 耗时 {time.monotonic() - started:.2f} 秒")


def stats_text(stats):
    return (f"总数 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failure']}")


def run_account(label, username, password, plan, today, dry_run, stats):
    if dry_run:
        with stage(label, 1, "配置预演"):
            planned_count = len(plan["tasks"]) if plan else 0
            stats["skipped"] += planned_count
            timeline(f"{label} · ✅ 账号格式有效，计划提交 {planned_count} 项")
            timeline(f"{label} · ⏭️ 离线跳过登录、校本化认证、待办查询和表单提交")
        return

    client = YibanClient()
    with stage(label, 1, "易班登录"):
        identity = client.login(username, password)
        if identity is not None:
            timeline(f"{label} · ✅ 登录成功 · 官方身份 {identity}")
        else:
            timeline(f"{label} · ✅ 登录成功")
    with stage(label, 2, "校本化认证"):
        auth_identity = client.certify()
        if auth_identity is not None and auth_identity != identity:
            timeline(f"{label} · ✅ 校本化认证成功 · 官方身份 {auth_identity}")
        else:
            timeline(f"{label} · ✅ 校本化认证成功")
    with stage(label, 3, "查询未完成打卡"):
        pending = client.pending(today)
        timeline(f"{label} · ✅ 已核验待办列表，共 {len(pending)} 项")
    with stage(label, 4, "检查提交范围"):
        selected = plan["tasks"] if plan else {}
        stats["skipped"] = len(pending.keys() - selected.keys())
        if stats["skipped"]:
            timeline(f"{label} · ⏭️ 跳过 {stats['skipped']} 项未指定的待办")
        if not selected:
            timeline(f"{label} · ⏭️ 只读查询完成，未开启该账号的提交")
        for index, (task_id, workflow_id) in enumerate(selected.items(), 1):
            try:
                if task_id not in pending:
                    raise TaskError("指定任务不在未完成列表中，无法确认状态")
                detail = client.detail(pending[task_id], workflow_id)
                timeline(f"{label} · 待办 {index} · ✅ 任务与工作流匹配")
                client.submit(detail, plan, today)
            except TaskError as error:
                stats["failure"] += 1
                timeline(f"{label} · 待办 {index} · ❌ {error}")
            else:
                stats["success"] += 1
                timeline(f"{label} · 待办 {index} · ✅ 服务确认提交成功")


def notification_selected():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode in FALSE_VALUES or mode not in ("", "auto", *TRUE_VALUES):
        return False
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selectors is None:
        return True
    script = Path(__file__).resolve()
    exact = {CATALOG_ID, script.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            exact.add(script.relative_to(root.resolve()).as_posix())
        except ValueError:
            pass
    return any(selector in exact or fnmatch.fnmatchcase(script.name, selector)
               for selector in re.split(r"[,;\s]+", selectors) if selector)


def notification_sender():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    send = getattr(api, "systemNotify", None)
    if callable(send):
        return send
    try:
        from notify import send
    except Exception:
        send = None
    if callable(send):
        return send
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    directory = os.getenv("QINGLONG_NOTIFY_DIR")
    if directory:
        paths.insert(0, Path(directory) / "notify.py")
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = getattr(module, "send", None)
            if callable(send):
                return send
        except Exception:
            continue
    return None


def notify_summary(body, dry_run):
    if dry_run:
        return "预演保持断网，未发送"
    try:
        if not notification_selected():
            return "已关闭或未列入通知范围"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                send = notification_sender()
                if send is None:
                    return "通知接口不可用"
                delivered = send(NAME, body)
        return "发送失败" if delivered is False else "已发送"
    except (Exception, SystemExit):
        return "发送失败"


def main():
    started = dt.datetime.now(BEIJING)
    start_clock = time.monotonic()
    dry_run = os.getenv("YIBAN_DRY_RUN", "").strip().lower() in TRUE_VALUES
    account_lines = [line.removesuffix("\r") for line in os.getenv("YIBAN_ACCOUNTS", "").split("\n") if line.strip()]
    total = len(account_lines)
    accounts = {"total": total, "success": 0, "failure": 0}
    tasks = dict.fromkeys(STAT_KEYS, 0)
    seen = set()
    mode = "dry-run" if dry_run else "live"
    configuration_error = False
    invalid_accounts = 0
    print(f"========== {NAME} ==========")
    timeline(f"开始时间 {started:%Y-%m-%d %H:%M:%S}（北京时间）")
    timeline(f"运行模式 {'离线预演' if dry_run else '正式运行'}，账号数 {total}")
    with stage("任务", 0, "加载配置"):
        try:
            optional_switch("YIBAN_DRY_RUN")
            if not total:
                raise TaskError("请设置 YIBAN_ACCOUNTS，每个非空行填写易班账号#密码")
            submit_enabled = optional_switch("YIBAN_ENABLE_CHECKIN")
            plans = read_plans(started.date(), account_lines) if submit_enabled else {}
            timeline(f"任务 · ✅ 账号配置已加载，提交开关{'开启' if submit_enabled else '关闭'}")
        except TaskError as error:
            timeline(f"任务 · ❌ {error}")
            configuration_error = True
            accounts["failure"] = total

    if not configuration_error:
        for index, line in enumerate(account_lines, 1):
            label = f"账号 {index}/{total}"
            stats = dict.fromkeys(STAT_KEYS, 0)
            account_started = time.monotonic()
            failed = False
            with stage(label, 0, "核对配置"):
                try:
                    username, delimiter, password = line.partition("#")
                    username = username.strip()
                    if not delimiter or not username or not password:
                        raise TaskError("账号行格式无效，须填写易班账号#密码")
                    if username in seen:
                        raise TaskError("同一账号重复配置")
                    seen.add(username)
                    plan = validate_plan(plans[username]) if username in plans else None
                except TaskError as error:
                    timeline(f"{label} · ❌ {error}")
                    invalid_accounts += 1
                    failed = True
            if not failed:
                try:
                    run_account(label, username, password, plan, started.date(), dry_run, stats)
                except TaskError as error:
                    timeline(f"{label} · ❌ {error}")
                    failed = True
                except ImportError:
                    timeline(f"{label} · ❌ 缺少运行依赖，请在青龙安装 pycryptodome")
                    failed = True
                except Exception:
                    timeline(f"{label} · ❌ 处理账号时出现运行错误")
                    failed = True
            failed = failed or bool(stats["failure"])
            for key in STAT_KEYS:
                tasks[key] += stats[key]
            accounts["failure" if failed else "success"] += 1
            timeline(f"{label} · {'❌ 账号失败' if failed else '✅ 账号通过'} · {stats_text(stats)} · "
                     f"耗时 {time.monotonic() - account_started:.2f} 秒")

    if configuration_error or invalid_accounts == total:
        status, status_text = "configuration-error", "配置错误"
    elif accounts["failure"]:
        partial = bool(accounts["success"] or tasks["success"])
        status, status_text = ("partial-failure", "部分失败") if partial else ("failure", "任务失败")
    elif dry_run:
        status, status_text = "dry-run", "预演通过"
    else:
        status, status_text = "success", "任务成功"
    exit_code = int(configuration_error or bool(accounts["failure"]))
    body = (f"{status_text}\n账号总数 {total}，成功 {accounts['success']}，失败 {accounts['failure']}\n"
            f"子任务{stats_text(tasks)}")
    _ql_run_footer, _ = random_text(dry_run=dry_run, timeout=3.0)
    notification = notify_summary((body + "\n" + _ql_run_footer), dry_run)
    finished = dt.datetime.now(BEIJING)
    elapsed = round(time.monotonic() - start_clock, 2)
    print("----------------------------------------")
    timeline(f"账号统计 · 总数 {total}，成功 {accounts['success']}，失败 {accounts['failure']}")
    timeline(f"子任务统计 · {stats_text(tasks)}")
    timeline(f"通知状态 · {notification}")
    timeline(f"完成时间 {finished:%Y-%m-%d %H:%M:%S}（北京时间）· 总耗时 {elapsed:.2f} 秒")
    timeline(f"最终状态 · {status_text}")
    summary = {"status": status, "mode": mode, "accounts": accounts, "tasks": {"total": sum(tasks.values()), **tasks},
               "startedAt": started.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
               "elapsedSeconds": elapsed, "notification": notification, "exitCode": exit_code}
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
