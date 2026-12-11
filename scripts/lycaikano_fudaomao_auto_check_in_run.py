#!/usr/bin/env python3
# name: 兰大辅导猫查寝签到
# cron: 10 22 * * *
# 来源: LYCaikano/fudaomao-auto-check-in, run.py
# 上游提交: d6821567a09e55556954f3f1c05c8fc43c01358a
# SPDX-License-Identifier: GPL-3.0
# Copyright (c) LYCaikano/fudaomao-auto-check-in contributors
"""
兰州大学辅导猫（fdm.lzu.edu.cn）查寝/考勤签到。

FDM_ACCOUNTS 必填：每行一个账号，格式为「校园卡号|密码」或「备注|校园卡号|密码」（仅在最前面的竖线处分割备注）。
也可用 FDM_USERNAME + FDM_PASSWORD 配置单账号（二者须同时设置）。
FDM_DRY_RUN=1 时完全断网，不读写会话文件、不调用通知。
FDM_STATE_DIR 持久化各账号 device_id、网关 token 与 fdm Cookie，默认 ~/.cache/fudaomao-checkin。
FDM_PHOTO_DIR 存放签到照片（jpg/png 等）；拍照任务必须配置且目录内至少有图。
FDM_PHOTO_MODE：random（默认）/ rotate / fixed；FDM_PHOTO_FIXED_NAME 配合 fixed 模式。
FDM_JITTER_MAX_SECONDS：非交互定时任务随机延迟上限（默认 0）。
FDM_SMS_CAPTCHA：网关登录需短信二次认证时填写验证码（定时任务无法交互输入）。
FDM_TIMEOUT：HTTP 超时秒数，默认 20。
QINGLONG_NOTIFY / QINGLONG_NOTIFY_SCRIPTS 控制青龙面板通知。
"""
# qinglong-notification-tasks: 查寝签到
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import datetime as dt
import fnmatch
import hashlib
import http.cookiejar
import json
import math
import os
import random
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_TITLE = "兰大辅导猫查寝签到"
CATALOG_ID = "3fd5310e42f8bb3b"
TASK_NAME = "查寝签到"

GATEWAY = "https://gateway.lzu.edu.cn:9000"
FDM_BASE = "https://fdm.lzu.edu.cn/wec-counselor-attendance-apps"
FDM_ENTRY = FDM_BASE + "/student/mobileStudent/index.html"
UA = "Mozilla/5.0 (Linux; Android 15; wv) MicroMessenger/8.0.47"
AES_KEY = b"QSfg26hg433BV42a"
PIC_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

CTX = ssl.create_default_context()
SSL_FALLBACK_CTX = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
SSL_FALLBACK_CTX.check_hostname = False
SSL_FALLBACK_CTX.verify_mode = ssl.CERT_NONE
_SSL_FALLBACK_WARNED = False

SECRETS: List[str] = []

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


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _now_local() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _stamp() -> str:
    return dt.datetime.now().strftime("%H:%M:%S")


def log_line(message: str) -> None:
    print(message, flush=True)


def log_stage(message: str) -> None:
    print("[%s] %s" % (_stamp(), message), flush=True)


def redact(text: str) -> str:
    out = str(text)
    for secret in sorted(SECRETS, key=len, reverse=True):
        if secret and len(secret) > 2:
            out = out.replace(secret, "[凭据已隐藏]")
    return re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已隐藏]", out)


class AuthError(Exception):
    pass


class ApiError(Exception):
    pass


class NetworkError(ApiError):
    pass


class ManualActionRequired(ApiError):
    pass


def aes_encrypt_hex(plain: str) -> str:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    raw = plain.encode("utf-8")
    if len(raw) % 16:
        raw += b"\x00" * (16 - len(raw) % 16)
    enc = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_KEY)).encryptor()
    return (enc.update(raw) + enc.finalize()).hex()


def aes_decrypt_hex(hexstr: str) -> str:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    dec = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_KEY)).decryptor()
    return (dec.update(bytes.fromhex(hexstr)) + dec.finalize()).rstrip(b"\x00").decode("utf-8", "replace")


class SessionStore:
    def __init__(self, state_dir: Path, *, dry_run: bool):
        self.state_dir = state_dir
        self.session_path = state_dir / "session.json"
        self.dry_run = dry_run
        self.device_id = ""
        self.login_token = ""
        self.gateway_token = ""
        if dry_run:
            self.device_id = "dry-run-device"
            return
        state_dir.mkdir(parents=True, exist_ok=True)
        if self.session_path.is_file():
            try:
                data = json.loads(self.session_path.read_text(encoding="utf-8"))
                self.device_id = str(data.get("device_id") or "")
                self.login_token = str(data.get("login_token") or "")
                self.gateway_token = str(data.get("gateway_token") or "")
            except (OSError, ValueError) as error:
                log_stage("⚠️ session 读取失败（%s），将重新生成" % type(error).__name__)
        if not self.device_id:
            self.device_id = str(uuid.uuid4())
            self.save()

    @property
    def has_tokens(self) -> bool:
        return bool(self.login_token and self.gateway_token)

    def save(self) -> None:
        if self.dry_run:
            return
        tmp = self.session_path.with_suffix(".tmp")
        payload = {
            "device_id": self.device_id,
            "login_token": self.login_token,
            "gateway_token": self.gateway_token,
        }
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.session_path)
        try:
            os.chmod(self.session_path, 0o600)
        except OSError:
            pass


def _is_cert_verify_error(e: BaseException) -> bool:
    if isinstance(e, ssl.SSLCertVerificationError):
        return True
    reason = getattr(e, "reason", None) or e
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    text = str(reason).upper()
    return "CERTIFICATE_VERIFY_FAILED" in text or "CERT VERIFY FAILED" in text


def _open_https(req: urllib.request.Request, timeout: float, opener=None, fallback_opener=None):
    global _SSL_FALLBACK_WARNED
    try:
        if opener is None:
            return urllib.request.urlopen(req, context=CTX, timeout=timeout)
        return opener.open(req, timeout=timeout)
    except (urllib.error.URLError, OSError) as e:
        if not _is_cert_verify_error(e):
            raise
        if not _SSL_FALLBACK_WARNED:
            parts = urllib.parse.urlsplit(req.full_url)
            target = parts.hostname or ""
            if parts.port:
                target += ":%d" % parts.port
            target += parts.path
            log_stage(
                "⚠️ %s 证书验证失败，本次请求将忽略证书验证后重试（每进程仅警告一次）" % target
            )
            _SSL_FALLBACK_WARNED = True
        if opener is None:
            return urllib.request.urlopen(req, context=SSL_FALLBACK_CTX, timeout=timeout)
        return fallback_opener.open(req, timeout=timeout)


def _http(req: urllib.request.Request, timeout: float) -> str:
    try:
        with _open_https(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code >= 500:
            raise NetworkError("网络错误: HTTP %d" % e.code)
        raise ApiError("HTTP %d" % e.code)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise NetworkError("网络错误: %s" % type(e).__name__)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class FdmClient:
    def __init__(self, state_dir: Path, *, dry_run: bool, timeout: float):
        self.dry_run = dry_run
        self.timeout = timeout
        self.cookies_path = state_dir / "cookies.txt"
        self.jar = http.cookiejar.LWPCookieJar(str(self.cookies_path))
        if not dry_run and self.cookies_path.is_file():
            try:
                self.jar.load(ignore_discard=True, ignore_expires=True)
            except Exception as error:
                log_stage("⚠️ Cookie 读取失败（%s）" % type(error).__name__)
        self.opener = urllib.request.build_opener(
            _NoRedirect,
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=CTX),
        )
        self.ssl_fallback_opener = urllib.request.build_opener(
            _NoRedirect,
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=SSL_FALLBACK_CTX),
        )

    def save_cookies(self) -> None:
        if self.dry_run:
            return
        try:
            self.jar.save(ignore_discard=True, ignore_expires=True)
            try:
                os.chmod(self.cookies_path, 0o600)
            except OSError:
                pass
        except OSError as error:
            log_stage("⚠️ Cookie 保存失败：%s" % type(error).__name__)

    def has_session(self) -> bool:
        return any(c.name == "MOD_AUTH_CAS" for c in self.jar)

    def clear_session(self) -> None:
        self.jar.clear()
        self.save_cookies()

    def _get(self, url: str) -> Tuple[int, Optional[str]]:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with _open_https(
                req,
                timeout=self.timeout,
                opener=self.opener,
                fallback_opener=self.ssl_fallback_opener,
            ) as r:
                return r.status, r.headers.get("Location")
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Location")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise NetworkError("网络错误: %s" % type(e).__name__)

    def login_chain(self, store: SessionStore) -> None:
        self.jar.clear()
        code, loc = self._get(FDM_ENTRY)
        if not loc:
            raise ApiError("查寝服务入口异常(%s)" % code)
        iap = urllib.parse.urljoin(FDM_ENTRY, loc)
        code, loc = self._get(iap)
        if not loc:
            raise ApiError("查寝认证跳转异常(%s)" % code)
        m = re.search(r"[?&]service=([^&]+)", urllib.parse.urljoin(iap, loc))
        if not m:
            raise ApiError("查寝认证参数缺失")
        svc = urllib.parse.unquote(m.group(1))
        st = get_st(store, svc, self.timeout)
        _, loc = self._get(svc + "&ticket=" + urllib.parse.quote(st))
        if loc:
            self._get(urllib.parse.urljoin(svc, loc))
        if not self.has_session():
            raise AuthError("查寝登录失败（未获得 MOD_AUTH_CAS）")
        self.save_cookies()
        log_stage("✅ 辅导猫会话已建立")

    def api(self, path: str, body: dict) -> dict:
        data = json.dumps(body, separators=(",", ":")).encode()
        req = urllib.request.Request(
            FDM_BASE + path,
            data=data,
            headers={
                "User-Agent": UA,
                "Content-Type": "application/json;charset=UTF-8",
                "X-Requested-With": "XMLHttpRequest",
            },
        )
        try:
            with _open_https(
                req,
                timeout=self.timeout,
                opener=self.opener,
                fallback_opener=self.ssl_fallback_opener,
            ) as r:
                text = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400:
                raise AuthError("会话失效(HTTP %d)" % e.code)
            raise ApiError("HTTP %d" % e.code)
        obj = json.loads(text) if text.lstrip().startswith("{") else None
        if obj is None:
            raise AuthError("会话失效（非 JSON 响应）")
        datas = obj.get("datas")
        if isinstance(datas, dict) and str(datas.get("WEC-HASLOGIN")).lower() == "false":
            raise AuthError("会话失效（空壳响应）")
        if str(obj.get("code")) != "0":
            msg = obj.get("message") or "操作失败"
            code = str(obj.get("code"))
            if re.fullmatch(r"[0-9A-Fa-f]{32}", code) or any(w in str(msg) for w in ("登录", "权限", "失效")):
                raise AuthError(str(msg))
            raise ApiError(str(msg))
        return datas if isinstance(datas, dict) else {"_raw": datas}

    def interval_months(self) -> dict:
        return self.api("/student/attendance/getStuIntervalMonths", {})

    def running_tasks(self) -> dict:
        return self.api("/student/attendance/getStuAttendacesInOneDay", {})

    def detail(self, sign_instance_wid: str, sign_wid: str) -> dict:
        return self.api(
            "/student/attendance/detailSignInstance",
            {"signInstanceWid": sign_instance_wid, "signWid": sign_wid},
        )

    def check_validation(self) -> bool:
        d = self.api("/student/attendance/checkValidation", {"deviceId": "", "qrUuid": ""})
        return d.get("validation") is True

    def upload_photo(self, jpeg: bytes) -> str:
        policy = self.api("/student/attendance/getUploadPolicy", {"fileType": 1})
        host, form = policy.get("host", ""), policy.get("formData") or {}
        if not host or not form:
            raise ApiError("获取上传凭证失败")
        file_name = policy.get("fileName") or "photo"
        content_type = policy.get("contentType") or "image/jpeg"
        boundary = "----fdm" + uuid.uuid4().hex
        parts = []
        for k, v in form.items():
            parts.append(
                ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (boundary, k, v)).encode()
            )
        parts.append(
            (
                "--%s\r\nContent-Disposition: form-data; name=\"file\"; "
                "filename=\"%s.png\"\r\nContent-Type: %s\r\n\r\n"
                % (boundary, file_name, content_type)
            ).encode()
        )
        parts.append(jpeg)
        parts.append(("\r\n--%s--\r\n" % boundary).encode())
        req = urllib.request.Request(
            host,
            data=b"".join(parts),
            headers={
                "User-Agent": UA,
                "Content-Type": "multipart/form-data; boundary=" + boundary,
            },
        )
        _http(req, timeout=max(60.0, self.timeout))
        r = self.api("/student/attendance/previewAttachment", {"ossKey": form.get("key", "")})
        url = r.get("_raw") if r.get("_raw") else r.get("url", "")
        if not url:
            raise ApiError("获取照片地址失败")
        return str(url)

    def submit_sign(self, sign_instance_wid, lng, lat, photo_url, position) -> None:
        self.api(
            "/student/attendance/submitSign",
            {
                "signInstanceWid": sign_instance_wid,
                "longitude": lng,
                "latitude": lat,
                "isMalposition": 0,
                "abnormalReason": "",
                "signPhotoUrl": photo_url,
                "position": position,
                "ticket": "",
                "uaIsCpadaily": False,
                "deviceId": "",
                "systemName": "",
                "systemVersion": "",
                "model": "",
            },
        )


def gateway_login(username: str, password: str, store: SessionStore, timeout: float) -> None:
    body = json.dumps(
        {
            "app_os": 2,
            "name": username,
            "pwd": password,
            "device_id": store.device_id,
            "divece_system": "15",
        },
        separators=(",", ":"),
    )
    req = urllib.request.Request(
        GATEWAY + "/eusp-unify-terminal/app-user/loginV2",
        data=aes_encrypt_hex(body).encode(),
        headers={
            "Content-Type": "application/json;charset=UTF-8",
            "Transfer-Encrypt": "true",
        },
    )
    resp = json.loads(aes_decrypt_hex(_http(req, timeout=timeout)))
    code = resp.get("code")
    if code == 20001:
        log_stage("▶️ 网关登录需短信二次认证")
        sid = (resp.get("data") or {}).get("session_id") or ""
        if not sid:
            raise ApiError("loginV2 未返回 session_id")
        _gateway_form(
            "/eusp-unify-terminal/app-user/sendPhoneCaptcha",
            {"deviceId": store.device_id, "sessionId": sid},
            timeout,
        )
        captcha = os.environ.get("FDM_SMS_CAPTCHA", "").strip()
        if not captcha:
            raise ManualActionRequired(
                "需要短信验证码：请设置环境变量 FDM_SMS_CAPTCHA 后重跑，或在交互环境手动完成登录并依赖 FDM_STATE_DIR 持久化 token"
            )
        vr = _gateway_form(
            "/eusp-unify-terminal/app-user/verifyPhoneCaptcha",
            {
                "deviceId": store.device_id,
                "sessionId": sid,
                "appOs": "1",
                "captcha": captcha,
            },
            timeout,
        )
        data = vr.get("data") or {}
    elif code == 1:
        data = resp.get("data") or {}
    else:
        raise ApiError("登录失败: code=%s %s" % (code, resp.get("message")))
    store.login_token = str(data.get("login_token") or "")
    store.gateway_token = str(data.get("gateway_token") or "")
    if not store.has_tokens:
        raise ApiError("登录响应缺少 token")
    store.save()
    log_stage("✅ 兰大网关登录成功")


def _gateway_form(path: str, params: dict, timeout: float) -> dict:
    req = urllib.request.Request(
        GATEWAY + path,
        data=urllib.parse.urlencode(params).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    r = json.loads(_http(req, timeout=timeout))
    if r.get("code") != 1:
        raise ApiError("%s 失败: %s %s" % (path, r.get("code"), r.get("message")))
    return r


def get_st(store: SessionStore, service: str, timeout: float) -> str:
    q = urllib.parse.urlencode({"loginToken": store.login_token, "serviceId": "", "service": service})
    req = urllib.request.Request(
        GATEWAY + "/eusp-unify-terminal/app-user/getSt?" + q,
        headers={"Authorization": store.gateway_token, "Transfer-Encrypt": "true"},
    )
    resp = json.loads(aes_decrypt_hex(_http(req, timeout=timeout)))
    if resp.get("code") != 1 or not resp.get("data"):
        raise AuthError("getSt 失败（login_token 已失效）: %s" % resp.get("message"))
    return resp["data"]


def in_window(begin: str, end: str) -> bool:
    try:
        b = time.mktime(time.strptime(begin, "%Y-%m-%d %H:%M"))
        e = time.mktime(time.strptime(end, "%Y-%m-%d %H:%M"))
    except (ValueError, OverflowError):
        return False
    return b <= time.time() <= e


def random_point_in_fence(fence: dict) -> Tuple[float, float]:
    lng, lat, radius = fence["lng"], fence["lat"], fence["radius"]
    r = radius * 0.8 * math.sqrt(random.random())
    theta = random.uniform(0, 2 * math.pi)
    dlat = r * math.cos(theta) / 111320.0
    dlng = r * math.sin(theta) / (111320.0 * math.cos(math.radians(lat)) or 1e-9)
    return round(lng + dlng, 6), round(lat + dlat, 6)


def disturb_photo(img):
    import numpy as np
    from PIL import Image
    w, h = img.size
    scale = 0.96 + random.random() * 0.04
    img = img.resize((max(32, int(w * scale)), max(32, int(h * scale))), Image.LANCZOS)
    gamma = 0.95 + random.random() * 0.10
    bright = random.randint(-3, 3)
    lut = [max(0, min(255, int(255 * (i / 255.0) ** gamma + bright))) for i in range(256)]
    img = img.point(lut * 3)
    a = np.asarray(img, dtype=np.float64)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sigma = (0.6 + random.random() * 0.8) + (0.6 + random.random() * 0.9) * np.sqrt(lum / 255.0 + 0.01)
    common = np.random.normal(0.0, sigma)
    noise = common[..., None] + np.random.normal(0.0, (sigma * 0.3)[..., None])
    return Image.fromarray(np.clip(a + noise, 0, 255).astype(np.uint8))


def pic_files(photo_dir: Path) -> List[Path]:
    if not photo_dir.is_dir():
        return []
    return sorted(
        photo_dir / f.name
        for f in photo_dir.iterdir()
        if f.is_file() and f.name.lower().endswith(PIC_EXTS)
    )


def pick_photo(photo_dir: Path, photo_mode: str, photo_fixed_name: str) -> bytes:
    files = pic_files(photo_dir)
    if not files:
        raise ApiError("照片目录为空，请配置 FDM_PHOTO_DIR 并放入签到照片")
    if photo_mode == "rotate":
        path = files[int(time.strftime("%Y%m%d")) % len(files)]
        log_stage("▶️ 轮换照片：%s" % path.name)
    elif photo_mode == "fixed" and photo_fixed_name and (photo_dir / photo_fixed_name).is_file():
        path = photo_dir / photo_fixed_name
        log_stage("▶️ 固定照片：%s" % path.name)
    else:
        path = random.choice(files)
        log_stage("▶️ 随机照片：%s" % path.name)
    try:
        import io
        from PIL import Image
        img = Image.open(path).convert("RGB")
        img.thumbnail((1600, 1600))
        try:
            img = disturb_photo(img)
        except ImportError:
            pass
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=random.randint(72, 92))
        return buf.getvalue()
    except ImportError:
        return path.read_bytes()


def signable_tasks(datas: dict) -> List[dict]:
    out, seen = [], set()
    for key in ("unSignedTasks", "registerLeaveTasks"):
        for t in datas.get(key) or []:
            wid = str(t.get("signInstanceWid", ""))
            if wid in seen:
                continue
            if in_window(str(t.get("singleTaskBeginTime", "")), str(t.get("singleTaskEndTime", ""))):
                seen.add(wid)
                out.append(t)
    return out


def parse_account_line(line: str) -> Dict[str, Any]:
    line = line.strip()
    if not line or line.startswith("#"):
        return {"valid": False, "note": "", "username": "", "password": "", "key": ""}
    pipe_count = line.count("|")
    if pipe_count == 0:
        note, username, password = "", line, ""
    elif pipe_count == 1:
        note = ""
        username, password = line.split("|", 1)
    else:
        note, cred = line.split("|", 1)
        note = note.strip()
        username, password = cred.split("|", 1)
    username = username.strip()
    password = password.strip()
    if username:
        SECRETS.append(username)
    if password:
        SECRETS.append(password)
    valid = bool(username and password)
    key = "%s|%s" % (username, password) if valid else line
    return {
        "valid": valid,
        "note": note,
        "username": username,
        "password": password,
        "key": key,
        "label": note or username,
    }


def load_accounts() -> List[Dict[str, Any]]:
    raw = os.environ.get("FDM_ACCOUNTS", "").strip()
    accounts: List[Dict[str, Any]] = []
    if raw:
        for line in raw.splitlines():
            acc = parse_account_line(line)
            if acc.get("username") or acc.get("note") or "|" in line:
                accounts.append(acc)
        return accounts
    user = os.environ.get("FDM_USERNAME", "").strip()
    pwd = os.environ.get("FDM_PASSWORD", "").strip()
    if user or pwd:
        if user:
            SECRETS.append(user)
        if pwd:
            SECRETS.append(pwd)
        accounts.append(
            {
                "valid": bool(user and pwd),
                "note": "",
                "username": user,
                "password": pwd,
                "key": "%s|%s" % (user, pwd),
                "label": user or "账号1",
            }
        )
    return accounts


def state_root() -> Path:
    raw = os.environ.get("FDM_STATE_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".cache" / "fudaomao-checkin"


def account_state_dir(root: Path, account_key: str) -> Path:
    digest = hashlib.sha256(account_key.encode("utf-8")).hexdigest()[:16]
    return root / digest


def maybe_jitter(max_seconds: int, dry_run: bool) -> None:
    if dry_run or max_seconds <= 0 or sys.stdin.isatty():
        return
    delay = random.randint(0, max_seconds)
    log_stage("▶️ 随机延迟 %d 秒" % delay)
    time.sleep(delay)


def ensure_session(
    fdm: FdmClient,
    store: SessionStore,
    username: str,
    password: str,
    timeout: float,
) -> None:
    if fdm.has_session():
        try:
            fdm.interval_months()
            log_stage("✅ 本地辅导猫会话仍有效")
            return
        except AuthError:
            log_stage("⚠️ 本地会话失效，重跑认证链")
    if store.has_tokens:
        try:
            fdm.login_chain(store)
            return
        except AuthError as e:
            log_stage("⚠️ 认证链失败（%s），重新登录" % redact(str(e)))
    gateway_login(username, password, store, timeout)
    fdm.login_chain(store)


def do_sign(
    fdm: FdmClient,
    task: dict,
    photo_dir: Path,
    photo_mode: str,
    photo_fixed_name: str,
) -> str:
    """Return outcome: success, skipped, already_complete."""
    name = str(task.get("taskName") or "?")
    wid = str(task.get("signInstanceWid", ""))
    detail = fdm.detail(wid, str(task.get("signWid", "")))
    mode = int(str(detail.get("signMode", 0)) or 0)
    if mode in (1, 2, 4):
        log_stage("⏭️ 「%s」需扫码签到，跳过" % name)
        return "skipped"
    if mode == 3:
        log_stage("⏭️ 「%s」需 IoT 设备签到，跳过" % name)
        return "skipped"
    if mode == 5:
        log_stage("⏭️ 「%s」需 NFC 签到，跳过" % name)
        return "skipped"
    fences = []
    for p in detail.get("signPlaceSelected") or []:
        try:
            fences.append(
                {
                    "lng": float(p["longitude"]),
                    "lat": float(p["latitude"]),
                    "radius": float(p.get("radius") or 0),
                    "address": p.get("address", ""),
                }
            )
        except (KeyError, TypeError, ValueError):
            pass
    if not fences:
        log_stage("⏭️ 「%s」无签到范围，跳过" % name)
        return "skipped"
    if fdm.check_validation():
        log_stage("⚠️ 「%s」触发风控验证，尝试空 ticket 提交" % name)
    fence = random.choice(fences)
    lng, lat = random_point_in_fence(fence)
    is_photo = str(detail.get("isPhoto", "0")) == "1"
    if is_photo and not pic_files(photo_dir):
        log_stage("⏭️ 「%s」需拍照但照片目录为空，跳过" % name)
        return "skipped"
    photo_url = fdm.upload_photo(pick_photo(photo_dir, photo_mode, photo_fixed_name)) if is_photo else ""
    try:
        fdm.submit_sign(wid, lng, lat, photo_url, fence["address"])
    except ApiError as e:
        raise ApiError("%s（若触发风控，请到企业微信手动完成）" % e)
    return "success"


def notify_listed(script_path: Path) -> bool:
    listing = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "").strip()
    if not listing:
        return True
    if listing in {"*", "all"}:
        return True
    tokens = re.split(r"[,;\s]+", listing)
    name = script_path.name
    stem = script_path.stem
    for item in tokens:
        item = item.strip()
        if not item:
            continue
        if item == CATALOG_ID or item == name or item == stem:
            return True
        if "*" in item or "?" in item:
            if fnmatch.fnmatch(name, item) or fnmatch.fnmatch(stem, item):
                return True
    return False


def notify_enabled() -> bool:
    value = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if value in {"0", "false", "no", "off"}:
        return False
    if value in {"1", "true", "yes", "on"}:
        return True
    return notify_listed(Path(__file__).resolve())


def try_qlapi_notify(title: str, content: str) -> bool:
    snippet = """
try:
    import QLAPI
except ImportError:
    sys.exit(2)
try:
    QLAPI.systemNotify(%s, %s)
except Exception:
    sys.exit(1)
sys.exit(0)
""" % (json.dumps(title, ensure_ascii=False), json.dumps(content, ensure_ascii=False))
    try:
        result = subprocess.run(
            [sys.executable, "-c", snippet],
            timeout=30,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return result.returncode == 0
    except Exception:
        return False


def try_notify_py(title: str, content: str) -> bool:
    program = """import sys, importlib.util
try:
    import notify
    r = notify.send(sys.argv[2], sys.argv[3])
except ImportError:
    spec = importlib.util.spec_from_file_location('ql_notify', sys.argv[1])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    r = mod.send(sys.argv[2], sys.argv[3])
sys.exit(1 if r is False else 0)
"""
    dirs = [os.environ.get("QINGLONG_NOTIFY_DIR", ""), "/ql/data/scripts", "/ql/scripts"]
    paths = [""] + [str(Path(d) / "notify.py") for d in dirs if d and (Path(d) / "notify.py").is_file()]
    for path in paths:
        try:
            result = subprocess.run(
                [sys.executable, "-c", program, path, title, content],
                timeout=30,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if result.returncode == 0:
                return True
        except Exception:
            continue
    return False


def deliver_notification(title: str, body: str, dry_run: bool) -> str:
    if not notify_enabled():
        return "已关闭"
    if dry_run:
        return "断网预演未发送"
    if try_qlapi_notify(title, body):
        return "已发送"
    if try_notify_py(title, body):
        return "已发送"
    return "不可用"


def build_notification_body(
    accounts_total: int,
    task_details: Dict[str, Dict[str, int]],
    account_lines: List[str],
    footer: str,
) -> str:
    lines = ["账号统计：共 %d 个" % accounts_total]
    for name, counts in task_details.items():
        lines.append(
            "%s — 成功 %d，已完成 %d，跳过 %d，失败 %d"
            % (
                name,
                counts.get("success", 0),
                counts.get("already_complete", 0),
                counts.get("skipped", 0),
                counts.get("failed", 0),
            )
        )
    lines.extend(account_lines)
    lines.append(footer)
    return "\n".join(lines)


def run_account(
    index: int,
    total: int,
    account: Dict[str, Any],
    *,
    dry_run: bool,
    timeout: float,
    photo_dir: Path,
    photo_mode: str,
    photo_fixed_name: str,
    jitter_max: int,
) -> Tuple[Dict[str, int], str, bool]:
    """Return per-task count deltas, summary line, account_failed."""
    counts = dict(success=0, already_complete=0, skipped=0, failed=0)
    log_line("==== 账号 %d/%d 开始 ====" % (index, total))
    label = account.get("label") or ("账号%d" % index)
    identity = label if not account.get("password") else (account.get("username") or label)
    if account.get("valid") and account.get("username"):
        log_stage("📌 账号标识 %s" % redact(str(identity)))

    if not account.get("valid"):
        counts["failed"] = 1
        log_stage("❌ 凭据行无效，缺校园卡号或密码")
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return counts, "账号%d：配置错误" % index, True

    if dry_run:
        counts["skipped"] = 1
        log_stage("⏭️ %s：断网预演，未发请求" % TASK_NAME)
        log_line("==== 账号 %d/%d 完成 ====" % (index, total))
        return counts, "账号%d：断网预演通过" % index, False

    maybe_jitter(jitter_max, dry_run=False)
    state_dir = account_state_dir(state_root(), account["key"])
    store = SessionStore(state_dir, dry_run=False)
    fdm = FdmClient(state_dir, dry_run=False, timeout=timeout)
    account_failed = False
    summary = "账号%d：未知结果" % index
    try:
        log_stage("▶️ 阶段 1 建立会话")
        ensure_session(fdm, store, account["username"], account["password"], timeout)
        datas = None
        for attempt in range(3):
            try:
                datas = fdm.running_tasks()
                break
            except AuthError:
                log_stage("⚠️ 查询任务时会话失效，重建会话")
                fdm.clear_session()
                ensure_session(fdm, store, account["username"], account["password"], timeout)
            except ApiError as e:
                if attempt >= 2:
                    raise
                log_stage("⚠️ 查询任务失败（%s），重试" % redact(str(e)))
                time.sleep(1)
        else:
            raise AuthError("查询任务连续失败")

        tasks = signable_tasks(datas or {})
        signed_n = len((datas or {}).get("signedTasks") or [])
        if not tasks:
            counts["already_complete"] = 1
            log_stage("☑️ 无可签到任务（今日已签 %d 项）" % signed_n)
            fdm.save_cookies()
            log_line("==== 账号 %d/%d 完成 ====" % (index, total))
            return counts, "账号%d：无可签到任务（已签 %d）" % (index, signed_n), False

        planned = len(tasks)
        log_stage("▶️ 阶段 2 %s：计划 %d 项" % (TASK_NAME, planned))
        processed = 0
        for seq, task in enumerate(tasks, 1):
            tname = str(task.get("taskName") or "?")
            started = time.monotonic()
            outcome = "failed"
            try:
                outcome = do_sign(fdm, task, photo_dir, photo_mode, photo_fixed_name)
            except AuthError:
                fdm.clear_session()
                try:
                    ensure_session(fdm, store, account["username"], account["password"], timeout)
                    outcome = do_sign(fdm, task, photo_dir, photo_mode, photo_fixed_name)
                except (AuthError, ApiError) as e:
                    outcome = "failed"
                    log_stage(
                        "❌ %d/%d 「%s」失败：%s，耗时 %.2f 秒"
                        % (seq, planned, tname, redact(str(e)), time.monotonic() - started)
                    )
            except ApiError as e:
                outcome = "failed"
                log_stage(
                    "❌ %d/%d 「%s」失败：%s，耗时 %.2f 秒"
                    % (seq, planned, tname, redact(str(e)), time.monotonic() - started)
                )
            if outcome == "skipped":
                log_stage(
                    "⏭️ %d/%d 「%s」跳过，耗时 %.2f 秒"
                    % (seq, planned, tname, time.monotonic() - started)
                )
            elif outcome == "success":
                elapsed = time.monotonic() - started
                log_stage("✅ %d/%d 「%s」签到成功，耗时 %.2f 秒" % (seq, planned, tname, elapsed))

            if outcome == "success":
                counts["success"] += 1
            elif outcome == "skipped":
                counts["skipped"] += 1
            elif outcome == "failed":
                counts["failed"] += 1
                account_failed = True
            processed += 1
            if processed % 10 == 0 or processed == planned:
                pct = int(100 * processed / planned) if planned else 100
                log_stage("📊 进度 %d/%d（%d%%）" % (processed, planned, pct))

        fdm.save_cookies()
        if counts["failed"]:
            account_failed = True
        summary = "账号%d：成功 %d 跳过 %d 失败 %d" % (
            index,
            counts["success"],
            counts["skipped"],
            counts["failed"],
        )
    except ManualActionRequired as e:
        counts["failed"] = max(1, counts["failed"] + 1)
        account_failed = True
        log_stage("❌ %s" % redact(str(e)))
        summary = "账号%d：需人工处理（%s）" % (index, redact(str(e)))
    except (AuthError, ApiError, NetworkError) as e:
        counts["failed"] = max(1, counts["failed"] + 1)
        account_failed = True
        log_stage("❌ 账号执行失败：%s" % redact(str(e)))
        summary = "账号%d：失败（%s）" % (index, redact(str(e)))

    log_line("==== 账号 %d/%d 完成 ====" % (index, total))
    return counts, summary, account_failed


def main() -> int:
    dry_run = _env_truthy("FDM_DRY_RUN")
    try:
        timeout = float(os.environ.get("FDM_TIMEOUT", "20"))
    except ValueError:
        timeout = 20.0
    timeout = max(5.0, min(timeout, 120.0))
    photo_mode = (os.environ.get("FDM_PHOTO_MODE") or "random").strip().lower()
    photo_fixed_name = (os.environ.get("FDM_PHOTO_FIXED_NAME") or "").strip()
    photo_dir = Path(os.environ.get("FDM_PHOTO_DIR", "").strip() or Path.cwd() / "pic")
    try:
        jitter_max = int(os.environ.get("FDM_JITTER_MAX_SECONDS", "0") or "0")
    except ValueError:
        jitter_max = 0

    started_wall = _now_local()
    run_mode = "断网预演" if dry_run else "正式执行"
    accounts = load_accounts()
    total = len(accounts)

    log_line("==== %s 开始 ====" % SCRIPT_TITLE)
    log_line("开始时间：%s" % started_wall)
    log_line("运行模式：%s" % run_mode)
    log_line("账号数量：%d" % total)

    task_details: Dict[str, Dict[str, int]] = {
        TASK_NAME: dict(success=0, already_complete=0, skipped=0, failed=0),
    }
    account_lines: List[str] = []
    account_failures = 0
    config_error = False

    if not accounts:
        config_error = True
        account_failures = 1
        task_details[TASK_NAME]["failed"] = 1
        log_stage("❌ 未配置 FDM_ACCOUNTS 或 FDM_USERNAME/FDM_PASSWORD")
    elif not any(a.get("valid") for a in accounts):
        config_error = True
        account_failures = len(accounts)
        task_details[TASK_NAME]["failed"] = len(accounts)
        log_stage("❌ 所有账号行均无效")

    for index, account in enumerate(accounts, 1):
        if config_error:
            break
        deltas, line, failed = run_account(
            index,
            total,
            account,
            dry_run=dry_run,
            timeout=timeout,
            photo_dir=photo_dir,
            photo_mode=photo_mode,
            photo_fixed_name=photo_fixed_name,
            jitter_max=jitter_max,
        )
        for key in deltas:
            task_details[TASK_NAME][key] = task_details[TASK_NAME].get(key, 0) + deltas[key]
        account_lines.append(redact(line))
        if failed:
            account_failures += 1

    td = task_details[TASK_NAME]
    task_total = td["success"] + td["already_complete"] + td["skipped"] + td["failed"]
    finish_wall = _now_local()

    if dry_run and not config_error:
        final_status = "断网预演"
    elif config_error:
        final_status = "配置错误"
    elif account_failures and account_failures < max(total, 1):
        final_status = "部分失败"
    elif account_failures:
        final_status = "失败"
    else:
        final_status = "成功"

    log_line("📊 === 汇总统计 ===")
    log_line(
        "任务统计 · 总数：%d · ✅ 成功：%d · ☑️ 已完成：%d · ⏭️ 跳过：%d · ❌ 失败：%d"
        % (task_total, td["success"], td["already_complete"], td["skipped"], td["failed"])
    )
    log_line("账号统计 · 总数：%d · ❌ 失败：%d" % (total, account_failures))
    log_line("完成时间：%s" % finish_wall)

    footer, _ = random_text(dry_run=dry_run)
    notify_body = build_notification_body(total, task_details, account_lines, footer)
    notify_status = deliver_notification(SCRIPT_TITLE, notify_body, dry_run)
    log_line("最终状态：%s" % final_status)
    log_line("通知状态：%s" % notify_status)

    if dry_run and not config_error:
        exit_code = 0
        summary_status = "dry-run"
    elif config_error:
        exit_code = 1
        summary_status = "configuration-error"
    elif account_failures:
        exit_code = 1
        summary_status = "partial-failure" if account_failures < total else "failure"
    else:
        exit_code = 0
        summary_status = "success"

    task_summary = {
        "status": summary_status,
        "mode": "dry-run" if dry_run else "live",
        "accountCount": total,
        "task_details": task_details,
        "notification": notify_status,
        "finishTime": finish_wall,
        "exitCode": exit_code,
    }
    print("TASK_SUMMARY=" + json.dumps(task_summary, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())