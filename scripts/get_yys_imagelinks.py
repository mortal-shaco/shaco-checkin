#!/usr/bin/env python3
# name: 阴阳师官网原画、CG 与绘卷
# cron: 11,28,39 2,9 * * *
# SPDX-License-Identifier: MIT
# 来源：cloudcranes/some_scripts，阴阳师/get_yys_imagelinks.py、get_yys_cgvideo.py
# 公告解析来源：CN-Grace/QinglongScripts，YysHuijuanTime.py。
# Copyright (c) 2023 qluser-alan
# Copyright (c) 2026 CN-Grace
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
"""查询阴阳师官网素材和绘卷公告，兼容原画、CG 和绘卷三个旧入口的参数。"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse
import contextlib
from urllib.error import HTTPError
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener


TITLE = "阴阳师官网原画、CG 与绘卷"
TZ = ZoneInfo("Asia/Shanghai")
OFFICIAL = "yys.163.com"
PICTURE_CDN = "yys.res.netease.com"
VIDEO_CDNS = {"yys.v.netease.com", "nie.v.netease.com"}
MEDIA_HOSTS = {OFFICIAL, PICTURE_CDN, *VIDEO_CDNS}
LIST_URL = f"https://{OFFICIAL}/news/update/"
PAGES = {"images": "https://yys.163.com/media/picture.html",
         "videos": "https://yys.163.com/media/video.html"}
DISABLED = {"0", "false", "no", "off"}
ENABLED = {"1", "true", "yes", "on"}
TIMEOUT = 20
PAGE_LIMIT = 4 * 1024 * 1024
MEDIA_LIMIT = 512 * 1024 * 1024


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


class Element:
    def __init__(self, tag="", attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def get(self, key):
        return self.attrs.get(key)

    def __getitem__(self, key):
        return self.attrs[key]

    def descendants(self):
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child.descendants()

    def find_all(self, tag):
        return [node for node in self.descendants() if node.tag == tag]

    def select(self, selector):
        tag, _, css_class = selector.partition(".")
        return [node for node in self.descendants()
                if (not tag or node.tag == tag)
                and (not css_class or css_class in (node.get("class") or "").split())]

    def select_one(self, selector):
        return next(iter(self.select(selector)), None)

    def get_text(self, strip=False):
        pieces = []
        for child in self.children:
            value = child.get_text(strip) if isinstance(child, Element) else child
            pieces.append(value.strip() if strip else value)
        return "".join(pieces)


class PageParser(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def flag(name, default="0"):
    value = os.environ.get(name, default).strip().lower()
    if value not in DISABLED | ENABLED:
        raise TaskError(f"{name} 必须为 1/0 或 true/false")
    return value in ENABLED


def safe_url(value, base=None, hosts=MEDIA_HOSTS):
    value = value.strip()
    value = urljoin(base, value) if base else value
    try:
        parts = urlsplit(value)
        if (parts.scheme != "https" or parts.hostname not in hosts or parts.username is not None
                or parts.password is not None or parts.port not in (None, 443)):
            raise ValueError
    except ValueError:
        raise TaskError("链接不属于已核实的网易 HTTPS 站点") from None
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))


class ServiceStop(TaskError):
    """The service requested authorization or asked the client to stop."""


class SecureRedirect(HTTPRedirectHandler):
    def __init__(self, validator):
        self.validator = validator

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.validator(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url, validator=safe_url):
    url = validator(url)
    try:
        response = build_opener(SecureRedirect(validator)).open(
            Request(url, headers={"User-Agent": "Mozilla/5.0 Qinglong-YYS/1.0", "Accept-Encoding": "identity"}),
            timeout=TIMEOUT)
    except HTTPError as error:
        if error.fp is not None:
            error.close()
        if error.code in (401, 403, 429):
            raise ServiceStop(f"官网 HTTP {error.code}，已停止本次访问") from None
        raise TaskError(f"官网 HTTP {error.code}") from None
    try:
        validator(response.geturl())
        if response.status != 200:
            raise TaskError("官网 HTTP 状态不是 200")
    except Exception:
        response.close()
        raise
    return response


def page_text(url):
    with request(url, lambda address: safe_url(address, hosts={OFFICIAL})) as response:
        data = response.read(PAGE_LIMIT + 1)
    if not data or len(data) > PAGE_LIMIT:
        raise TaskError("页面为空或超过大小限制")
    try:
        return data.decode("utf-8-sig")
    except UnicodeError:
        raise TaskError("页面编码不是 UTF-8") from None


def public_title(value):
    return re.sub(r"[\x00-\x1f\x7f]", " ", value).strip()[:100]


def filename(url, kind, title, used):
    digest = hashlib.sha256(url.encode()).hexdigest()[:12]
    if kind == "images":
        match = re.search(r"/(\d+/\d+)/", urlsplit(url).path)
        stem = match.group(1).replace("/", "_") if match else "image_" + digest
        extension = ".jpg"
    else:
        stem = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", title).strip(" .")[:100]
        stem = stem or "video_" + digest
        extension = ".mp4"
    name = stem + extension
    if name in used and used[name] != url:
        name = stem + "_" + digest + extension
    used[name] = url
    return name


def horizontal_art(soup):
    wrappers = soup.select("div.hengscroll")
    if len(wrappers) > 1:
        navigation = soup.select_one("div.tab-btn")
        labels = [item.get_text(strip=True) for item in navigation.find_all("a")] if navigation else []
        if len(labels) != len(wrappers) or labels.count("横版") != 1:
            raise TaskError("无法确认横版原画区与官方分类的对应关系")
        tabs = wrappers[labels.index("横版")].select("div.tab-cont")
    elif wrappers:
        tabs = wrappers[0].select("div.tab-cont")
    else:
        tabs = soup.select("div.tab-cont")
    if not tabs:
        raise TaskError("原画目录缺少横版素材区")
    entries = []
    for mask in tabs[0].select("div.mask"):
        for anchor in mask.find_all("a"):
            href = (anchor.get("href") or "").strip()
            size = anchor.get_text(strip=True).lower()
            if href and (size == "1920x1080" or re.search(r"/1920x1080[.]jpe?g(?:[?#]|$)", href, re.I)):
                entries.append((href, "原画"))
                break
    return entries


def parse_media(html, kind, legacy_output=False):
    parser = PageParser()
    parser.feed(html)
    parser.close()
    if kind == "images":
        raw = horizontal_art(parser.root)
    else:
        raw = []
        for tab in parser.root.select(".tab-cont"):
            for item in tab.select(".item2"):
                media, title = item.select_one(".item"), item.select_one(".title")
                if media is None or not media.get("data-src") or title is None:
                    raise TaskError("视频目录条目缺少链接或标题")
                label = public_title(title.get_text(strip=True))
                if not label:
                    raise TaskError("视频标题为空")
                raw.append((media["data-src"], label))
    if not raw:
        raise TaskError("官网目录未返回可核验素材")
    hosts = {OFFICIAL, PICTURE_CDN} if kind == "images" else {OFFICIAL, *VIDEO_CDNS}
    seen, used, result = set(), {}, []
    for link, title in raw:
        url = safe_url(link, PAGES[kind], hosts)
        # The former CG entry indexed videos by title. The artwork entry identified URL variants.
        key = title if legacy_output and kind == "videos" else url
        if key in seen:
            continue
        seen.add(key)
        if legacy_output:
            if kind == "images":
                match = re.search(r"/(\d+/\d+)/", url)
                title = match.group(1).replace("/", "_") if match else "unknown_filename"
            name = legacy_filename(title, url, "video" if kind == "videos" else "image")
        else:
            name = filename(url, kind, title, used)
        result.append((url, title, name))
    return result


def valid_media(prefix, kind):
    if kind == "images":
        return (prefix.startswith(b"\xff\xd8\xff") or prefix.startswith(b"\x89PNG\r\n\x1a\n")
                or prefix.startswith(b"GIF8") or (prefix.startswith(b"RIFF") and prefix[8:12] == b"WEBP"))
    return len(prefix) >= 12 and prefix[4:8] == b"ftyp"


def download(url, path, kind, limit_bytes=MEDIA_LIMIT):
    if path.is_symlink():
        raise TaskError("目标为符号链接，拒绝写入")
    if path.exists():
        with path.open("rb") as stream:
            if not valid_media(stream.read(32), kind):
                raise TaskError("已有文件未通过素材格式检查，请人工检查")
        return "alreadyComplete"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        hosts = {PICTURE_CDN, OFFICIAL} if kind == "images" else {*VIDEO_CDNS, OFFICIAL}
        with request(url, lambda address: safe_url(address, hosts=hosts)) as response:
            mime = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
            if mime in {"text/html", "application/json"}:
                raise ServiceStop("资源服务返回非媒体页面，已停止本次访问")
            length = response.headers.get("Content-Length")
            expected = int(length) if length else None
            if expected is not None and not 0 < expected <= limit_bytes:
                raise TaskError("素材大小超出限制")
            prefix = response.read(32)
            if not valid_media(prefix, kind):
                raise TaskError("响应不是预期的图片或 MP4 视频")
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".yys-", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(prefix)
                total = len(prefix)
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > limit_bytes:
                        raise TaskError("素材超过大小限制")
                    stream.write(chunk)
                if expected is not None and total != expected:
                    raise TaskError("素材传输不完整")
                stream.flush()
                os.fsync(stream.fileno())
        # 硬链接发布完整文件，不覆盖并发任务或用户已有文件。
        os.link(temporary, path)
        return "success"
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def video_history(folder):
    path = folder / "downloaded_videos.txt"
    if path.is_symlink():
        raise TaskError("视频历史文件为符号链接，拒绝读写")
    names = set(path.read_text(encoding="utf-8").splitlines()) if path.exists() else set()
    return path, names


def record_video(path, names, title):
    if title in names:
        return
    if path.is_symlink():
        raise TaskError("视频历史文件为符号链接，拒绝写入")
    with path.open("a", encoding="utf-8") as stream:
        stream.write(title + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    names.add(title)


def legacy_filename(title, url, task):
    clean = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', title).strip(' .')[:90] or 'resource'
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f'{clean}_{digest}.{"mp4" if task == "video" else "jpg"}'


def file_digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path, data):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            json.dump(data, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def notify_summary(body, dry):
    if os.environ.get("QINGLONG_NOTIFY", "1").strip().lower() in DISABLED:
        log("通知：已关闭")
        return "disabled"
    if dry:
        log("通知预演（未联网）：" + body)
        return "dry-run"
    helper = '''import importlib, importlib.util, json, os, sys
from pathlib import Path
try:
    module = importlib.import_module("notify")
except ImportError:
    paths = []
    if os.environ.get("QINGLONG_NOTIFY_DIR"):
        paths.append(Path(os.environ["QINGLONG_NOTIFY_DIR"]) / "notify.py")
    paths.extend([Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")])
    path = next((p for p in paths if p.is_file()), None)
    if path is None:
        sys.exit(1)
    spec = importlib.util.spec_from_file_location("qinglong_notify", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
title, body = json.load(sys.stdin)
module.send(title, body)
'''
    try:
        subprocess.run([sys.executable, "-c", helper],
                       input=json.dumps([TITLE, body]), text=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=30, check=True)
        log("通知：已发送")
        return "sent"
    except Exception:
        log("⚠️ 通知不可用或发送失败，保留业务退出码")
        return "unavailable"



def now():
    return datetime.now(TZ)


def official_url(url):
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.netloc == OFFICIAL
            and parts.path.startswith("/news/update/") and not parts.query and not parts.fragment)


def fetch_news(url):
    def validate(address):
        if not official_url(address):
            raise TaskError("公告链接不属于网易阴阳师维护公告")
        return address
    with request(url, validate) as result:
        raw = result.read(2 * 1024 * 1024 + 1)
    if not raw or len(raw) > 2 * 1024 * 1024:
        raise TaskError("公告内容为空或超过大小限制")
    return raw.decode("utf-8-sig")


class Announcements(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag != "a":
            return
        title = attrs.get("title", "").strip()
        url = urljoin(LIST_URL, attrs.get("href", ""))
        if ("维护更新公告" in title and official_url(url)
                and re.fullmatch(r"/news/update/\d+/\d+_\d+\.html", urlsplit(url).path)):
            item = {"title": title, "url": url}
            if item not in self.items:
                self.items.append(item)


class Body(HTMLParser):
    """跟踪嵌套 div，避免正文被内层 div 截断。"""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts = []
        self.done = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if not self.depth and not self.done and tag == "div" and (
                attrs.get("id") == "NIE-art" or
                {"artText", "art-con"}.intersection(attrs.get("class", "").split())):
            self.depth = 1
        elif self.depth and tag == "div":
            self.depth += 1
        if self.depth:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.depth:
            self.parts.append("\n")
            if tag == "div":
                self.depth -= 1
                self.done = self.depth == 0

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)


def parse_activity(content, title, publication_url=""):
    match = re.search(r"((?:SP|SSR|SR)?[一-龥]+追忆绘卷活动)", content)
    if not match:
        match = re.search(r"([\s\S]{0,50}追忆绘卷活动)", content)
    if not match:
        return None
    name = re.sub(r"[\n\r]+", "", match[1]).strip()[-30:]
    surrounding = content[max(0, match.start() - 100):match.end() + 300]
    dates = re.search(
        r"(\d{1,2})月(\d{1,2})日[^\d]*[-—~～至][^\d]*(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})",
        surrounding)
    if not dates:
        raise TaskError("发现绘卷活动，但时间格式无法核验")
    year_match = re.search(r"(\d{4})年", title)
    url_date = re.search(r"/news/update/(\d{8})/", publication_url)
    sm, sd, em, ed = map(int, dates.groups()[:4])
    try:
        if url_date:
            published = datetime.strptime(url_date[1], "%Y%m%d")
            year = published.year + int(published.month == 12 and sm == 1) - int(published.month == 1 and sm == 12)
        else:
            year = int(year_match[1]) if year_match else now().year
        start = datetime(year, sm, sd, tzinfo=TZ)
        end_year = year + int(em < sm)
        end = datetime.strptime(f"{end_year}-{em:02d}-{ed:02d} {dates[5]}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        if end <= start:
            raise ValueError()
    except ValueError:
        raise TaskError("活动日期无效或结束时间早于开始时间") from None
    return {"name": name, "start_time": start.strftime("%Y-%m-%d"),
            "end_time": end.strftime("%Y-%m-%d %H:%M"),
            "start_note": "维护后", "end_note": dates[5]}


def save_activity(path, ann, activity):
    data = {"last_update": "", "latest_announcement": {}, "huijuan_activity": {}, "history": []}
    if path.is_symlink():
        raise TaskError("绘卷 JSON 不可为符号链接")
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("history"), list):
                raise ValueError()
            if any(not isinstance(h, dict) for h in data["history"]):
                raise ValueError()
        except Exception:
            raise TaskError("原 JSON 无法读取或结构无效；已保留原文件") from None
    today = now().strftime("%Y-%m-%d")
    data.update(last_update=today, latest_announcement={**ann, "date": today}, huijuan_activity=activity)
    if not any(h.get("name") == activity["name"] and h.get("start") == activity["start_time"] for h in data["history"]):
        data["history"].append({"date": today, "name": activity["name"],
                                "start": activity["start_time"], "end": activity["end_time"]})
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temporary = f.name
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    except Exception:
        raise TaskError("JSON 保存失败") from None
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)



SCHEDULE = {
    (None, 2, 39): "huijuan",
    (6, 9, 11): "videos",
    (6, 9, 28): "images",
}
MEDIA_MODES = ("images", "videos")
TASK_NAMES = {"images": "原画", "videos": "CG 视频", "huijuan": "追忆绘卷"}
COUNTS = ("success", "alreadyComplete", "skipped", "failure")


def scheduled_mode(at):
    return SCHEDULE.get((at.weekday(), at.hour, at.minute)) or SCHEDULE.get((None, at.hour, at.minute))


def selected_media(default):
    aliases = {"image": "images", "images": "images", "video": "videos", "videos": "videos"}
    values = os.environ.get("YYS_TASKS", default).strip().split(",")
    try:
        return tuple(dict.fromkeys(aliases[item.strip().lower()] for item in values))
    except KeyError:
        raise TaskError("YYS_TASKS 只接受 image/images、video/videos 及其组合") from None


def media_options(kind, layout):
    configured_root = os.environ.get("YYS_OUTPUT_DIR", "").strip()
    override_key = "YYS_IMAGE_DIR" if kind == "images" else "YYS_VIDEO_DIR"
    explicit = os.environ.get(override_key, "").strip()
    legacy = layout == "legacy" or (layout == "auto" and bool(configured_root) and not explicit)
    if legacy and not configured_root:
        raise TaskError("旧视频入口模式需要 YYS_OUTPUT_DIR")
    legacy_kind = "image" if kind == "images" else "video"
    folder = Path(configured_root).expanduser() / legacy_kind if legacy else Path(
        explicit or ("./yys原画" if kind == "images" else "./yys视频")).expanduser()
    key = "YYS_VIDEO_LIMIT" if kind == "videos" else ""
    try:
        limit = int(os.environ.get(key, os.environ.get("YYS_LIMIT", "0") if legacy else "0")) if key else int(
            os.environ.get("YYS_LIMIT", "0")) if legacy else 0
        interval = float(os.environ.get("YYS_VIDEO_INTERVAL", "2")) if kind == "videos" else 0
        if limit < 0 or not 0 <= interval <= 3600:
            raise ValueError
    except ValueError:
        raise TaskError("数量必须是非负整数，视频间隔须为 0 至 3600 秒") from None
    return folder, legacy, limit, interval


def synthetic_media(kind):
    if kind == "images":
        return """<div class="tab-btn"><a>手机壁纸</a><a>横版</a><a>竖版</a></div>
        <div class="hengscroll"><div class="tab-cont"><div class="mask">
        <a href="https://yys.res.netease.com/fictional/phone.jpg">1920x1080</a>
        </div></div></div><div class="hengscroll"><div class="tab-cont"><div class="mask">
        <a href="https://yys.res.netease.com/fictional/20261201/7/1920x1080.jpg">1920x1080</a>
        </div></div></div><div class="hengscroll"><div class="tab-cont"><div class="mask">
        <a href="https://yys.res.netease.com/fictional/vertical.jpg">1080x1920</a>
        </div></div></div>"""
    return """<div class="tab-cont"><div class="item2"><div class="item"
    data-src="https://yys.v.netease.com/fixture/video.mp4 "></div>
    <div class="title">CG 预演素材</div></div></div>"""


@contextlib.contextmanager
def write_lock(directory, name):
    from fcntl import flock, LOCK_EX, LOCK_UN
    directory.mkdir(parents=True, exist_ok=True)
    lock_path = directory / name
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "rb") as lock:
        flock(lock.fileno(), LOCK_EX)
        try:
            yield
        finally:
            flock(lock.fileno(), LOCK_UN)


def legacy_download(url, target, kind, manifest_path, manifest):
    record = manifest.get(target.name)
    if target.is_symlink():
        raise TaskError("目标是符号链接，已保留原文件")
    if target.exists():
        if (isinstance(record, dict) and target.is_file() and target.stat().st_size == record.get("bytes")
                and file_digest(target) == record.get("sha256")):
            return "alreadyComplete"
        raise TaskError("旧媒体文件未通过清单校验，已保留原文件")
    status = download(url, target, kind, limit_bytes=2 * 1024 ** 3)
    try:
        entry = {"bytes": target.stat().st_size, "sha256": file_digest(target)}
        atomic_json(manifest_path, {**manifest, target.name: entry})
    except OSError as error:
        if status == "success" and not target.is_symlink():
            target.unlink(missing_ok=True)
        raise TaskError("下载清单保存失败，已移除本次未登记文件") from error
    manifest[target.name] = entry
    return status


def write_media(media, folder, legacy, kind, limit, interval, counts):
    manifest = {}
    with write_lock(folder, ".qinglong-yys-media.lock"):
        if legacy:
            manifest_path = folder / "downloaded_resources.json"
            if manifest_path.is_symlink():
                raise TaskError("旧下载清单是符号链接")
            if manifest_path.exists():
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                    if not isinstance(manifest, dict):
                        raise ValueError
                except (OSError, ValueError):
                    raise TaskError("旧下载清单无效，已保留原文件") from None
        elif kind == "videos":
            history, titles = video_history(folder)
        downloaded = 0
        for url, title, name in media:
            mark = time.monotonic()
            if limit and downloaded >= limit:
                counts["skipped"] += 1
                continue
            try:
                if legacy:
                    status = legacy_download(url, folder / name, kind, manifest_path, manifest)
                else:
                    status = download(url, folder / name, kind)
                    if kind == "videos":
                        record_video(history, titles, title)
                counts[status] += 1
                icon = "✅ 下载完成" if status == "success" else "☑️ 已有已核验文件"
                log(f"{icon}：{name}；耗时 {time.monotonic()-mark:.2f} 秒")
                if status == "success":
                    downloaded += 1
                    if interval:
                        time.sleep(interval)
            except ServiceStop:
                raise
            except Exception as error:
                counts["failure"] += 1
                detail = str(error) if isinstance(error, TaskError) else "媒体请求或文件操作失败"
                log(f"❌ 素材处理失败：{name}；{detail}；耗时 {time.monotonic()-mark:.2f} 秒")


def run_media(kind, writing, dry, layout, counts):
    folder, legacy, limit, interval = media_options(kind, layout)
    html = synthetic_media(kind) if dry else page_text(PAGES[kind])
    media = parse_media(html, kind, legacy_output=legacy)
    log(f"✅ 目录已核验；发现 {len(media)} 项{TASK_NAMES[kind]}")
    if writing and not dry and (not legacy or os.environ.get("YYS_DOWNLOAD", "0") == "1"):
        write_media(media, folder, legacy, kind, limit, interval, counts)
        return
    displayed = media[:limit] if legacy and limit else media
    key = "skipped" if dry else "success"
    counts[key] += len(displayed)
    for _, _, name in displayed:
        log(f"{'⏭️ 断网预演通过' if dry else '✅ 素材已确认'}：{name}")


def inspect_huijuan(output, dry, counts):
    if dry:
        index_html = '<a title="2026年12月30日维护更新公告" href="/news/update/20261230/12345_1234567.html">预演公告</a>'
    else:
        index_html = fetch_news(LIST_URL)
    index = Announcements()
    index.feed(index_html)
    if not index.items:
        raise TaskError("官网未返回可核验的维护公告")
    for position, ann in enumerate(index.items[:5], 1):
        read_at = time.monotonic()
        page = ('<div class="artText"><div>SSR测试式神追忆绘卷活动</div>'
                '<p>12月30日维护后 - 1月6日23:59</p></div>') if dry else fetch_news(ann["url"])
        body = Body()
        body.feed(page)
        text = re.sub(r"\n+", "\n", "".join(body.parts)).strip()
        if not text:
            raise TaskError("较新公告结构无法核验，已停止选择历史结果")
        activity = parse_activity(text, ann["title"], ann["url"])
        log(f"✅ 第 {position} 条维护公告已核验；耗时 {time.monotonic()-read_at:.2f} 秒")
        if activity:
            break
    else:
        raise TaskError("最近五条公告中未找到可核验的追忆绘卷")
    end = datetime.strptime(activity["end_time"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    log(f"✅ {activity['name']}；开始 {activity['start_time']}（维护后）；结束 {activity['end_time']}")
    if dry:
        counts["skipped"] += 1
        log("⏭️ 断网预演通过；绘卷 JSON 未读取或写入")
    else:
        with write_lock(output.parent, f".{output.name}.qinglong.lock"):
            save_activity(output, ann, activity)
        counts["success"] += 1
        log("✅ JSON 原子保存成功")
    return f"{activity['name']} {activity['start_time']} 至 {activity['end_time']}" if now() < end else "目前无活动"


class Arguments(argparse.ArgumentParser):
    def error(self, _message):
        raise TaskError("运行参数无效，请查看 --help")


def main(argv=None):
    began, started = time.monotonic(), now()
    counts = dict.fromkeys(COUNTS, 0)
    details, stages = [], []
    dry = os.environ.get("YYS_DRY_RUN", "").strip().lower() in ENABLED
    dry_huijuan = os.environ.get("YYS_HUIJUAN_DRY_RUN", "").strip().lower() in ENABLED
    stopped, writing, mode = False, False, "scheduled"
    config_failure = False
    log(f"==== {TITLE} 开始 ====")
    log(f"🕐 开始时间：{started:%Y-%m-%d %H:%M:%S}")
    log("📝 账号数量：0（官网公开信息）")
    try:
        parser = Arguments(description=__doc__)
        parser.add_argument("--mode", choices=("scheduled", "images", "videos", "huijuan", "media", "all"), default="scheduled")
        parser.add_argument("--layout", choices=("auto", "classic", "legacy"), default="auto")
        args = parser.parse_args(argv)
        dry = flag("YYS_DRY_RUN")
        dry_huijuan = flag("YYS_HUIJUAN_DRY_RUN")
        mode = args.mode
        if mode == "scheduled":
            picked = scheduled_mode(started)
            modes = MEDIA_MODES + ("huijuan",) if dry else ((picked,) if picked else ())
        elif mode == "media":
            modes = selected_media("videos" if args.layout == "legacy" or os.environ.get("YYS_OUTPUT_DIR") else "images")
        elif mode == "all":
            modes = MEDIA_MODES + ("huijuan",)
        else:
            modes = (mode,)
        if any(item in MEDIA_MODES for item in modes):
            writing = flag("YYS_DOWNLOAD")
        log(f"🎯 运行模式：{'断网预演' if dry or (dry_huijuan and modes == ('huijuan',)) else '官网查询'}")
        log(f"📋 任务计划：{mode} · {','.join(modes) or '无计划任务'}")
        if not modes:
            counts["skipped"] += 1
            log("⏭️ 当前时点没有原排期任务")
        for index, kind in enumerate(modes, 1):
            stamp = time.monotonic()
            before = counts.copy()
            label = TASK_NAMES[kind]
            log(f"🎯 [{index}/{len(modes)}] 开始{label}")
            try:
                if kind in MEDIA_MODES:
                    layout = args.layout
                    if mode == "scheduled" and not dry and args.layout == "auto":
                        layout = "legacy" if kind == "videos" else "classic"
                    run_media(kind, writing, dry, layout, counts)
                else:
                    output = Path(os.environ.get("YYS_HUIJUAN_OUTPUT", "").strip())
                    offline = dry or dry_huijuan
                    if not offline and (not output.is_absolute() or output.suffix.lower() != ".json"):
                        raise TaskError("绘卷模式需设置 YYS_HUIJUAN_OUTPUT 为绝对 JSON 路径")
                    details.append(inspect_huijuan(output, offline, counts))
            except ServiceStop as error:
                counts["failure"] += 1
                stopped = True
                details.append(str(error))
                log(f"❌ {label}：{error}")
            except Exception as error:
                counts["failure"] += 1
                reason = str(error) if isinstance(error, TaskError) else "官网请求或本地处理失败（详情已脱敏）"
                details.append(f"{label}：{reason}")
                log(f"❌ {label}：{reason}")
            delta = {key: counts[key]-before[key] for key in counts}
            second = round(time.monotonic()-stamp, 3)
            stages.append({"mode": kind, "seconds": second, **delta})
            phase_icon = '❌' if delta['failure'] else '⏭️' if delta['skipped'] and not delta['success'] else '✅'
            log(f"{phase_icon} [{index}/{len(modes)}] {label} · 成功 {delta['success']} · 已完成 {delta['alreadyComplete']} · "
                f"跳过 {delta['skipped']} · 失败 {delta['failure']} · {second:.3f} 秒")
            log(f"📊 任务进度：{index}/{len(modes)} ({index / len(modes):.1%})")
            if stopped:
                break
    except TaskError as error:
        modes = ()
        counts["failure"] += 1
        config_failure = True
        details.append(str(error))
        log("🎯 运行模式：配置检查")
        log(f"❌ {error}")

    offline = dry or (dry_huijuan and (modes == ("huijuan",) or config_failure))
    code = int(counts["failure"] > 0)
    if config_failure:
        status = "configuration-error"
    elif stopped:
        status = "service-stopped"
    elif code:
        status = "partial-failure" if counts["success"] or counts["alreadyComplete"] else "failure"
    elif offline:
        status = "dry-run"
    else:
        status = "success" if modes else "skipped"
    total = sum(counts.values())
    totals = (f"任务统计：总数 {total} · 成功 {counts['success']} · 已完成 {counts['alreadyComplete']} · "
              f"跳过 {counts['skipped']} · 失败 {counts['failure']}\n账号统计：总数 0 · 成功 0 · 已完成 0 · 跳过 0 · 失败 0")
    footer, _ = random_text(dry_run=offline or stopped or not modes, timeout=3)
    notify_at = time.monotonic()
    summary = "\n".join([f"状态 {status}", totals, *details, footer])
    notification = notify_summary(summary, offline) if modes or config_failure else "skipped"
    notify_elapsed = time.monotonic() - notify_at
    ended, elapsed = now(), round(time.monotonic()-began, 3)
    status_label = {"configuration-error": "配置错误", "service-stopped": "服务停止", "partial-failure": "部分失败",
                    "failure": "失败", "dry-run": "断网预演", "success": "成功", "skipped": "跳过"}[status]
    log("=" * 60)
    log("📊 === 汇总统计 ===")
    log(f"📋 任务统计 · 总数：{total}")
    log(f"✅ 成功：{counts['success']}")
    log(f"☑️ 已完成：{counts['alreadyComplete']}")
    log(f"⏭️ 跳过：{counts['skipped']}")
    log(f"❌ 失败：{counts['failure']}")
    log("👥 账号统计 · 总数：0")
    log(f"📢 通知状态：{notification} · {notify_elapsed:.3f} 秒")
    log(f"⏱️ 总耗时：{elapsed:.3f} 秒")
    log(f"🕐 完成时间：{ended:%Y-%m-%d %H:%M:%S}")
    log(f"🎉 最终状态：{status_label}")
    log(f"==== {TITLE} 完成 ====")
    result = dict(task=TITLE, mode=mode, workflows=modes, status=status, startTime=started.isoformat(),
                  finishTime=ended.isoformat(), accounts=0, successfulAccounts=0, failedAccounts=0,
                  totalTasks=total, failed=counts["failure"], **counts, stages=stages,
                  durationSeconds=elapsed, notification=notification, exitCode=code)
    print("TASK_SUMMARY=" + json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
