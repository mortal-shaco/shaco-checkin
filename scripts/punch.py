# -*- coding: utf-8 -*-
# name: 足下成长打卡
# cron: 24 11 * * *
# SPDX-License-Identifier: MIT
# 上游作者 wazhrrr，源自 https://github.com/wazhrrr/zuxia-Checkin
# Copyright (c) 2026 gnor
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

"""足下成长。默认核验登录并查询当日记录，指定打卡类型后才提交。"""

from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
import contextlib
import fnmatch
import importlib
import importlib.util
import json
import math
import os
import random
import re
import sys
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

TITLE = "足下成长打卡"
CATALOG_ID = "b5e39961b8952301"
BASE_URL = "https://ai.cqzuxia.com"
TOKEN_PATH = "/connect/token"
LIST_PATH = "/growing/api/StuTask/GetStuDailyList"
DAILY_PATH = "/growing/api/StuTask/SaveStuDailyAssignment"
ELEVATE_PATH = "/growing/api/StuTask/SaveStuElevateAssignment"
UPLOAD_PATH = "/oss/api/SmartFiles/UpLoadFormFile"
TASKS = {
    "学习": (DAILY_PATH, "1", "学习", None, False),
    "运动": (DAILY_PATH, "0", "运动", None, True),
    "风-健康": (ELEVATE_PATH, "0", "运动", "其它", True),
    "风-思维": (ELEVATE_PATH, "1", "学习", "其他", True),
    "风-技术": (ELEVATE_PATH, "2", "学习", "其他", True),
}
IMAGE_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".bmp": "image/bmp", ".gif": "image/gif",
}
APP_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36 Edg/157.0.0.0"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Origin": BASE_URL,
    "Referer": BASE_URL + "/stu-growing/",
}
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
RATE_HINTS = ("速率限制", "频率过快", "操作频繁", "请求过于频繁", "rate limit",
              "too many requests")
IMAGE_LIMIT = 20 * 1024 * 1024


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
    """构造时只传入固定提示或 HTTP 状态码。"""


class ConfigurationError(TaskError):
    pass


class AuthError(TaskError):
    pass


class RateLimit(TaskError):
    pass


class TemporaryError(TaskError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def lines(name):
    return [line.removesuffix("\r") for line in os.getenv(name, "").split("\n") if line.strip()]


def env_bool(name, default):
    value = os.getenv(name, "").strip().lower()
    if value and value not in ENABLED | DISABLED:
        raise ConfigurationError(f"{name} 必须为 1 或 0")
    return value in ENABLED if value else default


def number(name, default, parse, minimum):
    try:
        value = parse(os.getenv(name, str(default)))
        if math.isfinite(value) and value >= minimum:
            return value
    except (ValueError, OverflowError):
        pass
    raise ConfigurationError(f"{name} 须为不小于 {minimum} 的有效数字")


def json_object(raw, label):
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        raise ConfigurationError(f"{label} 必须是有效的 JSON 对象") from None
    if not isinstance(value, dict):
        raise ConfigurationError(f"{label} 必须是 JSON 对象")
    return value


def header_value(value):
    return isinstance(value, str) and bool(value.strip()) and all(
        32 <= ord(character) < 127 for character in value
    )


def bearer_value(value):
    return header_value(value) and not any(character.isspace() for character in value)


def credentials(line):
    kind, sep, value = line.partition("|")
    if not sep:
        kind, value = "access", line
    kind = kind.strip()
    if kind in {"access", "refresh", "cookie"} and value.strip():
        field = {"access": "access_token", "refresh": "refresh_token", "cookie": "cookie"}[kind]
        fields = {field: value}
    elif kind in {"oauth", "password"}:
        fields = json_object(value, "账号行中的凭据")
        if kind == "password" and not fields.get("username"):
            raise ConfigurationError("密码模式须提供 username 和 password")
    else:
        raise ConfigurationError("账号行须使用访问令牌或受支持的凭据类型")
    allowed = {"access_token", "refresh_token", "cookie", "username", "password",
               "code", "client_id", "client_secret", "tenant_id"}
    if (fields.keys() - allowed
            or any(not isinstance(value, str) for value in fields.values())
            or any(key in fields and not fields[key] for key in fields.keys() - {"code"})
            or bool(fields.get("username")) != bool(fields.get("password"))
            or bool(fields.get("client_id")) != bool(fields.get("client_secret"))
            or not any(fields.get(k) for k in ("access_token", "refresh_token", "cookie", "username"))):
        raise ConfigurationError("账号行的凭据字段无效、缺失或未成对填写")
    if (fields.get("access_token") and not bearer_value(fields["access_token"])
            or fields.get("cookie") and not header_value(fields["cookie"])):
        raise ConfigurationError("访问令牌或 Cookie 包含无效字符")
    return fields


def account_rows():
    primary = lines("PUNCH_ACCOUNTS")
    if primary:
        return primary
    refreshes, cookies = lines("PUNCH_REFRESH_TOKEN"), lines("PUNCH_COOKIE")
    if refreshes and cookies:
        if len(refreshes) != len(cookies):
            raise ConfigurationError("旧版刷新令牌与 Cookie 数量不同，请改用 PUNCH_ACCOUNTS")
        return ["oauth|" + json.dumps({"refresh_token": refresh, "cookie": cookie})
                for refresh, cookie in zip(refreshes, cookies)]
    return [f"refresh|{value}" for value in refreshes] or [f"cookie|{value}" for value in cookies]


def get_json(opener, request, timeout, limit, *, oauth=False):
    try:
        with opener.open(request, timeout=timeout) as response:
            if not 200 <= response.status < 300:
                raise TaskError(f"请求被拒绝（HTTP {response.status}）")
            if "json" not in response.headers.get("Content-Type", "").lower():
                raise TaskError("接口未返回 JSON")
            data = response.read(limit + 1)
    except HTTPError as error:
        status = error.code
        error.close()
        if status == 429:
            raise RateLimit("收到 HTTP 429 限流响应") from None
        if status in (401, 403) or oauth and status == 400:
            raise AuthError(f"认证被拒绝（HTTP {status}）") from None
        if 300 <= status < 400:
            raise AuthError(f"接口发生重定向（HTTP {status}）") from None
        if 500 <= status < 600:
            raise TemporaryError(f"服务端暂时不可用（HTTP {status}）") from None
        raise TaskError(f"请求被拒绝（HTTP {status}）") from None
    except (URLError, OSError, HTTPException):
        raise TemporaryError("网络连接或响应读取失败") from None
    if len(data) > limit:
        raise TaskError("响应超过大小上限")
    try:
        obj = json.loads(data)
    except (ValueError, RecursionError):
        raise TaskError("响应不是有效的 JSON") from None
    if not isinstance(obj, dict):
        raise TaskError("响应结构无效")
    return obj


def business_result(obj, *, oauth=False):
    code, success = obj.get("code"), obj.get("success")
    zero = (type(code) is int and code == 0) or code == "0"
    if (
        success is False
        or (success is not None and type(success) is not bool)
        or (code is not None and not zero)
        or obj.get("error")
    ):
        message = obj.get("msg") or obj.get("message") or ""
        message = message.lower() if isinstance(message, str) else ""
        if code in (429, "429") or any(hint in message for hint in RATE_HINTS):
            raise RateLimit("收到业务限流响应")
        if oauth or code in (401, 403, "401", "403") or "登录" in message or "未授权" in message:
            raise AuthError("接口拒绝认证，请核对账号凭据")
        raise TaskError("接口明确拒绝本次操作")
    if oauth:
        token_type = obj.get("token_type", "bearer")
        if not bearer_value(obj.get("access_token")) or not isinstance(token_type, str) or token_type.lower() != "bearer":
            raise AuthError("认证接口未返回有效的 Bearer 访问令牌")
    elif not (zero or success is True):
        raise TaskError("接口未返回明确的业务成功标志")
    return obj


def rate_retry(operation):
    for attempt in range(4):
        try:
            return operation()
        except RateLimit:
            if attempt == 3:
                raise
            pause = 30 * 2 ** attempt + random.uniform(0, 3)
            log(f"⚠️ 服务端明确限流，约 {pause:.0f} 秒后重试（第 {attempt + 1}/3 次）")
            time.sleep(pause)


class Service:
    def __init__(self, credentials):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.authorization = {}
        self.credentials = credentials
        self.secrets = {value for key, value in credentials.items()
                        if key in {"access_token", "refresh_token", "cookie", "password",
                                   "client_id", "client_secret", "code"}}
        cookie = credentials.get("cookie", "")
        self.secrets.update(part.partition("=")[2].strip() for part in cookie.split(";")
                            if part.partition("=")[2].strip())
        self.reported_identities = set()

    def report_identity(self, obj):
        data = obj.get("data")
        nodes = [obj, data] if isinstance(data, dict) else [obj]
        for node in tuple(nodes):
            nodes.extend(node[key] for key in ("userInfo", "profile") if isinstance(node.get(key), dict))
        for node in nodes:
            for key in ("nickname", "nickName", "username", "userName", "displayName", "publicUid", "publicUID", "uid"):
                value = node.get(key)
                if not isinstance(value, str) and type(value) is not int:
                    continue
                identity = str(value)
                phone_like = (
                    key not in {"publicUid", "publicUID", "uid"}
                    and re.fullmatch(r"\+?[\d\s()-]{7,}", identity)
                    and 10 <= sum(character.isdecimal() for character in identity) <= 15
                )
                if (
                    not identity.strip() or not identity.isprintable() or phone_like
                    or any(secret and (identity == secret or len(secret) >= 6 and secret in identity)
                           for secret in self.secrets)
                    or identity in self.reported_identities
                ):
                    continue
                self.reported_identities.add(identity)
                log(f"官方账号身份 {key}={identity}")

    def request(self, path, method="GET", *, query=None, body=None, content_type=None, oauth=False):
        url = BASE_URL + path + (f"?{urlencode(query)}" if query else "")
        headers = dict(APP_HEADERS)
        if not oauth:
            headers.update(self.authorization)
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(url, data=body, headers=headers, method=method)
        obj = get_json(self.opener, request, 20, 2 * 1024 * 1024, oauth=oauth)
        obj = business_result(obj, oauth=oauth)
        if oauth:
            self.secrets.update(obj[key] for key in ("access_token", "refresh_token")
                                if isinstance(obj.get(key), str))
        self.report_identity(obj)
        return obj

    def exchange(self, shared_client, refresh):
        fields = self.credentials
        client = fields if fields.get("client_id") else shared_client
        if not client:
            raise AuthError("密码登录或令牌换发须配置对应的 OAuth 应用凭据")
        self.secrets.update((client["client_id"], client["client_secret"]))
        form = {key: client[key] for key in ("client_id", "client_secret")}
        if refresh:
            form.update(grant_type="refresh_token", refresh_token=fields["refresh_token"])
        else:
            form.update(grant_type="password", username=fields["username"], password=fields["password"],
                        code=fields.get("code", ""), vid="", tenant_id=fields.get("tenant_id", "32"))
        obj = rate_retry(lambda: self.request(
            TOKEN_PATH, "POST", body=urlencode(form).encode("ascii"),
            content_type="application/x-www-form-urlencoded", oauth=True,
        ))
        log("✅ OAuth 接口已换发访问令牌")
        return obj["access_token"]

    def list_today(self):
        now = datetime.now()
        for attempt in range(3):
            try:
                obj = rate_retry(lambda: self.request(LIST_PATH, query={"Year": now.year, "Month": now.month}))
                break
            except TemporaryError:
                if attempt == 2:
                    raise
                log(f"⚠️ 记录查询暂时失败，重试（第 {attempt + 1}/2 次）")
                time.sleep(0.8 * 2 ** attempt)
        days = obj.get("data")
        if not isinstance(days, list) or any(not isinstance(day, dict) or not isinstance(day.get("date"), str)
                                             for day in days):
            raise TaskError("每日记录响应结构不符合预期")
        today = []
        for day in days:
            if day["date"].startswith(f"{now:%Y-%m-%d}"):
                records = day.get("stuDailyAssList")
                if records is None and "stuDailyAssList" in day:
                    continue
                if not isinstance(records, list) or any(not isinstance(record, dict)
                                                        or type(record.get("assType")) not in (str, int)
                                                        for record in records):
                    raise TaskError("当日任务记录结构不符合预期")
                today.extend(records)
        log(f"✅ 登录态有效：当月返回 {len(days)} 天数据，当天已有 {len(today)} 条每日任务记录")
        return today

    def authenticate(self, shared_client):
        fields = self.credentials
        methods = ("access_token", "refresh_token", "username", "cookie")
        for method in methods:
            if not fields.get(method):
                continue
            try:
                if method == "cookie":
                    self.authorization = {"Cookie": fields["cookie"]}
                else:
                    token = fields[method] if method == "access_token" else self.exchange(
                        shared_client, refresh=method == "refresh_token")
                    self.authorization = {"Authorization": "Bearer " + token}
                    if fields.get("cookie"):
                        self.authorization["Cookie"] = fields["cookie"]
                return self.list_today()
            except AuthError as error:
                log(f"⚠️ {error}")
        raise AuthError("未能核验登录，请更新该账号凭据")


def normalize_text(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def comment_text(fallback):
    return random_text([fallback])[0]



def collect_images(paths):
    images = set()
    try:
        for raw in paths:
            path = Path(raw).expanduser()
            if path.is_symlink() or not path.exists():
                raise ConfigurationError("图片路径不存在或是符号链接")
            if path.is_file():
                if path.suffix.lower() not in IMAGE_MIME:
                    raise ConfigurationError("指定的图片文件格式不受支持")
                images.add(path.resolve())
                continue
            if not path.is_dir():
                raise ConfigurationError("图片路径须为普通文件或目录")
            root = path.resolve()
            for child in root.rglob("*"):
                if (child.suffix.lower() in IMAGE_MIME and not child.is_symlink()
                        and child.is_file() and child.resolve().is_relative_to(root)):
                    images.add(child.resolve())
    except (OSError, ValueError, RuntimeError):
        raise ConfigurationError("无法读取配置的图片路径") from None
    if not images:
        raise ConfigurationError("选中的任务需要图片，请配置可用的图片文件或目录")
    return sorted(images)


def multipart_image(path):
    try:
        with path.open("rb") as file:
            content = file.read(IMAGE_LIMIT + 1)
    except OSError:
        raise TaskError("所选图片无法读取") from None
    if not 0 < len(content) <= IMAGE_LIMIT:
        raise TaskError("所选图片为空或超过 20 MiB")
    boundary = uuid.uuid4().hex
    fields = {"bucketName": "stu-growing", "filePath": f"student-pc/{datetime.now():%Y%m%d}", "FileType": "1"}
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("ascii")
        for name, value in fields.items()
    ]
    suffix = path.suffix.lower()
    parts.extend([
        (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{uuid.uuid4().hex}{suffix}"\r\n'
         f"Content-Type: {IMAGE_MIME[suffix]}\r\n\r\n").encode("ascii"),
        content,
        f"\r\n--{boundary}--\r\n".encode("ascii"),
    ])
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def punch(service, task, pool, image_count, fallback):
    path, asstype, default_text, tag, need_image = task
    files = []
    if need_image:
        chosen = random.sample(pool, image_count) if image_count <= len(pool) else random.choices(pool, k=image_count)
        for index, image in enumerate(chosen, 1):
            body, mime = multipart_image(image)
            obj = rate_retry(lambda: service.request(UPLOAD_PATH, "POST", body=body, content_type=mime))
            data = obj.get("data")
            file_id = data.get("id") if isinstance(data, dict) else None
            if not ((isinstance(file_id, str) and file_id.strip()) or type(file_id) is int and file_id > 0):
                raise TaskError("图片上传未返回有效文件标识")
            files.append(file_id)
            log(f"✅ 图片 {index}/{image_count} 上传已核验")
    payload = {"ASSType": asstype, "Comment": comment_text(fallback or default_text),
               "ImgJson": json.dumps(files, ensure_ascii=False, separators=(",", ":"))}
    if tag:
        payload["Tag"] = tag
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    rate_retry(lambda: service.request(path, "POST", body=body, content_type="application/json; charset=utf-8"))
    return "success", "打卡成功，接口已确认"


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise ConfigurationError("命令行参数有误，请用 --help 查看用法，凭据请通过环境变量配置")


@dataclass
class Settings:
    names: list
    shared_client: dict
    pools: dict
    image_count: int
    delay: float
    skip_done: bool
    fallback: str


def configure(args, dry):
    raw_types = args.types if args.types is not None else os.getenv("PUNCH_TYPES", "")
    chosen = {name.strip() for name in raw_types.split(",") if name.strip()}
    if args.check:
        chosen.clear()
    if chosen == {"all"}:
        chosen = set(TASKS)
    if chosen - TASKS.keys():
        raise ConfigurationError("打卡类型无效，可选学习、运动、风-健康、风-思维、风-技术或 all")
    names = [name for name in TASKS if name in chosen]
    client_raw = os.getenv("PUNCH_OAUTH_CLIENT", "")
    client = json_object(client_raw, "PUNCH_OAUTH_CLIENT") if client_raw else {}
    if client_raw and (client.keys() != {"client_id", "client_secret"}
                       or not all(isinstance(value, str) and value.strip() for value in client.values())):
        raise ConfigurationError("PUNCH_OAUTH_CLIENT 须包含 client_id 和 client_secret")
    image_count = number("PUNCH_IMAGE_COUNT", 1, int, 1)
    delay = number("PUNCH_DELAY", 10, float, 0)
    skip_done = env_bool("PUNCH_SKIP_IF_DONE", True)
    fallback = normalize_text(os.getenv("PUNCH_FALLBACK_TEXT", ""))
    if fallback and (len(fallback) > 280 or not fallback.isprintable()):
        raise ConfigurationError("PUNCH_FALLBACK_TEXT 须为最多 280 字的可显示文字")

    pools = {}
    image_tasks = [name for name in names if TASKS[name][4]]
    if image_tasks:
        raw_paths = os.getenv("PUNCH_TASK_IMAGE_PATHS", "")
        per_task = json_object(raw_paths, "PUNCH_TASK_IMAGE_PATHS") if raw_paths else {}
        if per_task.keys() - {name for name, task in TASKS.items() if task[4]} or any(
            not isinstance(paths, list) or not paths
            or any(not isinstance(path, str) or not path.strip() for path in paths)
            for paths in per_task.values()
        ):
            raise ConfigurationError("PUNCH_TASK_IMAGE_PATHS 须按需图任务填写非空路径数组")
        common = [path.strip() for path in lines("PUNCH_IMAGE_PATHS")]
        if not dry:
            image_pools = {}
            for name in image_tasks:
                paths = tuple(args.images or per_task.get(name) or common)
                if paths not in image_pools:
                    image_pools[paths] = collect_images(paths)
                pools[name] = image_pools[paths]
    return Settings(names, client, pools, image_count, delay, skip_done, fallback)


def stage(stats, number, title, operation):
    started = time.monotonic()
    log(f"阶段 {number} · {title} 开始")
    try:
        status, message = operation()
    except ConfigurationError as error:
        status, message = "configuration-error", str(error)
    except TaskError as error:
        status, message = "failure", str(error)
    except Exception:
        status, message = "failure", "该阶段发生未预期错误"
    outcome = "failure" if status == "configuration-error" else status
    stats[outcome] += 1
    log(f"{ICONS[outcome]} 阶段 {number} · {title} {message}（{time.monotonic() - started:.2f} 秒）")
    return status


def account(number, row, settings, dry):
    started = time.monotonic()
    log(f"──── 账号 {number} ────")
    stats = Counter()
    service = None
    today = []

    def verify():
        nonlocal service, today
        fields = credentials(row)
        needs_exchange = not fields.get("access_token") and not fields.get("cookie")
        if needs_exchange and not (fields.get("client_id") or settings.shared_client):
            raise ConfigurationError("仅使用刷新令牌或密码时须配置对应的 OAuth 应用凭据")
        if dry:
            return "skipped", "预演已核对凭据格式，未发送登录或查询请求"
        service = Service(fields)
        today = service.authenticate(settings.shared_client)
        for record in today:
            kind = {"0": "运动", "1": "学习"}.get(str(record.get("assType")), "其他")
            score = record.get("score")
            if type(score) is int or type(score) is float and math.isfinite(score):
                log(f"当日记录 · {kind} · 积分 {score}")
            else:
                log(f"当日记录 · {kind}")
        return "success", "登录核验及记录查询完成"

    verification = stage(stats, 1, "核验登录与查询每日记录", verify)
    for index, name in enumerate(settings.names, 2):
        task = TASKS[name]

        def execute():
            if verification in {"failure", "configuration-error"}:
                return "skipped", "账号前置核验未通过"
            if dry:
                detail = f"拟上传 {settings.image_count} 张图片并提交" if task[4] else "拟提交文字打卡"
                return "skipped", f"预演{detail}，未发送"
            if settings.skip_done and task[0] == DAILY_PATH and any(
                str(record.get("assType")) == task[1] for record in today
            ):
                return "alreadyComplete", "已有同类每日记录，跳过提交"
            return punch(service, task, settings.pools.get(name), settings.image_count, settings.fallback)

        stage(stats, index, name, execute)
        if not dry and verification == "success" and index < len(settings.names) + 1 and settings.delay:
            time.sleep(random.uniform(settings.delay * 0.7, settings.delay * 1.3))
    log(f"账号 {number} 统计 {format_stats(stats)}，耗时 {time.monotonic() - started:.2f} 秒")
    return stats, verification == "configuration-error"


def format_stats(stats):
    return (f"总任务 {sum(stats.values())}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，"
            f"跳过 {stats['skipped']}，失败 {stats['failure']}")


def notification_enabled():
    mode = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if mode not in {"", "auto"}:
        return mode in ENABLED
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if not selection:
        return False
    path = Path(__file__).resolve()
    names = {CATALOG_ID, path.name}
    for root in (Path("/ql/data/scripts"), Path("/ql/scripts")):
        if path.is_relative_to(root):
            names.add(path.relative_to(root).as_posix())
    for index, part in enumerate(path.parts):
        if part == "scripts":
            names.add("/".join(path.parts[index + 1:]))
    for selector in re.split(r"[,;\s]+", selection.strip()):
        if selector in names or ("/" not in selector and fnmatch.fnmatchcase(path.name, selector)):
            return True
    return False


def notification_sender():
    qlapi = globals().get("QLAPI")
    if callable(sender := getattr(qlapi, "systemNotify", None)):
        return sender
    try:
        module = importlib.import_module("notify")
        if callable(sender := getattr(module, "send", None)):
            return sender
    except (Exception, SystemExit):
        pass
    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    if directory := os.getenv("QINGLONG_NOTIFY_DIR"):
        paths.insert(0, Path(directory).expanduser() / "notify.py")
    for path in paths:
        try:
            if path.is_file():
                spec = importlib.util.spec_from_file_location("_qinglong_notify", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if callable(sender := getattr(module, "send", None)):
                    return sender
        except (Exception, SystemExit):
            continue
    return None


def notify(summary_text, dry):
    if dry:
        return "预演，未发送"
    try:
        if not notification_enabled():
            return "已关闭或未选中"
        with open(os.devnull, "w", encoding="utf-8") as sink:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
                sender = notification_sender()
                if sender is None:
                    return "不可用"
                outcome = sender(TITLE, summary_text)
        return "发送失败" if outcome is False else "已调用通知"
    except (Exception, SystemExit):
        return "发送失败"


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = Arguments(description="足下成长登录核验与按需打卡", allow_abbrev=False)
    parser.add_argument("--dry-run", action="store_true", help="完全离线预演")
    parser.add_argument("--check", action="store_true", help="只查询登录态和每日记录")
    parser.add_argument("-t", "--types", help="逗号分隔的打卡类型，或 all")
    parser.add_argument("-i", "--images", action="append", help="显式指定图片目录或文件，可重复")

    started = time.monotonic()
    begin = datetime.now().astimezone()
    rows, results = [], []
    config_error = False
    interrupted = unexpected = False
    account_config_errors = 0
    dry = "--dry-run" in sys.argv[1:] or os.getenv("PUNCH_DRY_RUN", "").strip().lower() in ENABLED
    if "-h" in sys.argv[1:] or "--help" in sys.argv[1:]:
        parser.print_help()
        return 0
    log(f"════════ {TITLE} ════════")
    log(f"开始时间 {begin.isoformat(timespec='seconds')}")
    log(f"运行模式 {'断网预演' if dry else '实际执行'}")
    config_started = time.monotonic()
    log("阶段 0 · 核对运行配置")
    try:
        try:
            rows = account_rows()
        finally:
            log(f"账号总数 {len(rows)}")
        args = parser.parse_args()
        env_bool("PUNCH_DRY_RUN", False)
        if not rows:
            raise ConfigurationError("请在 PUNCH_ACCOUNTS 填写账号凭据，每行一个账号")
        settings = configure(args, dry)
        log(f"✅ 阶段 0 · 配置核对完成（{time.monotonic() - config_started:.2f} 秒）")
        for index, row in enumerate(rows, 1):
            stats, bad_credentials = account(index, row, settings, dry)
            results.append(stats)
            account_config_errors += bad_credentials
    except ConfigurationError as error:
        config_error = True
        log(f"❌ 阶段 0 · 配置错误 · {error}（{time.monotonic() - config_started:.2f} 秒）")
    except KeyboardInterrupt:
        log("⚠️ 运行中断")
        interrupted = True
    except Exception:
        log("❌ 运行发生未预期错误")
        unexpected = True

    successes = sum(not item["failure"] for item in results) if not dry else 0
    previewed = sum(not item["failure"] for item in results) if dry else 0
    failed = len(rows) - successes - previewed
    totals = Counter()
    for item in results:
        totals.update(item)
    if interrupted:
        status, label, exit_code = "failure", "已中断", 130
    elif unexpected:
        status, label, exit_code = "failure", "失败", 1
    elif config_error or rows and account_config_errors == len(rows):
        status, label, exit_code = "configuration-error", "配置错误", 2
    elif failed:
        status, label, exit_code = ("partial-failure", "部分失败", 1) if successes or previewed else (
            "failure", "失败", 1)
    elif dry:
        status, label, exit_code = "dry-run", "预演完成", 0
    else:
        status, label, exit_code = "success", "成功", 0
    task_stats = f"账号总数 {len(rows)}，成功 {successes}，失败 {failed}，预演 {previewed}"
    footer, _ = random_text(dry_run=dry or status == "configuration-error", timeout=3.0)
    notification = notify(f"{label}\n{task_stats}\n{format_stats(totals)}\n{footer}", dry)
    finished = datetime.now().astimezone()
    elapsed = round(time.monotonic() - started, 2)
    log("────────────────────────────")
    log(f"任务统计 {task_stats}")
    log(f"子任务统计 {format_stats(totals)}")
    log(f"通知状态 {notification}")
    log(f"完成时间 {finished.isoformat(timespec='seconds')}，总耗时 {elapsed:.2f} 秒")
    log(f"最终状态 {label}")
    summary = {
        "status": status, "mode": "dry-run" if dry else "live", "exitCode": exit_code,
        "accounts": {"total": len(rows), "success": successes, "failure": failed, "previewed": previewed},
        "tasks": {key: totals[key] for key in ICONS},
        "elapsedSeconds": elapsed, "notification": notification,
        "startedAt": begin.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
    }
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
