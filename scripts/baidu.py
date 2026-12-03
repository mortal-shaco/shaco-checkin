#!/usr/bin/env python3
# name: 百度站点提交
# cron: 36 2 * * *
# 来源: Sitoi/dailycheckin dailycheckin/baidu/main.py
# 上游提交: 135cc236e59ac4f14bcddc44acb3cbb3ed6010b5，许可证: MIT
# 原始文件没有额外版权声明。保留上游署名，改写版本同样采用 MIT 许可证。
# BAIDU: 每行一个 JSON 对象，包含 data_url、submit_url，可选 times（默认 1）。
# 在百度搜索资源平台获取自己站点的 API 提交地址（含 site 和 token），
# 使用 HTTPS 地址；data_url 为自己的公开 UTF-8 文本清单，每行一个站点 URL。
# 默认沿用 02:36；如需使用原聚合 09:41，在青龙修改这条专用任务的 Cron。
# BAIDU_DRY_RUN=1 完全离线预演；QINGLONG_NOTIFY=0 关闭通知。
# 兼容 DAILY_ACCOUNTS 中 BAIDU|JSON 对象。DAILY_DRY_RUN=1 只预演这些迁移账号。
# 迁移账号默认只提交一次。显式次数只用于明确零条成功、未拒绝且剩余配额为正的回执。
# MIT License
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import datetime
import fnmatch
import http.client
import ipaddress
import json
import os
import posixpath
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request


TITLE = "百度站点提交"
MAX_BYTES = 1024 * 1024
MIGRATED_LIST_MAX_BYTES = 1800000
TIMEOUT = 15
SUBMIT_BATCH = 2000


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


def log(message):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {message}", flush=True)


def public_url(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        raise ValueError("网址格式错误")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("必须使用无用户信息及片段的 HTTPS 网址")
    if parsed.port not in (None, 443):
        raise ValueError("仅支持 HTTPS 默认端口")
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith((".local", ".localhost")):
        raise ValueError("不支持本地地址")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not address.is_global:
            raise ValueError("不支持非公网地址")
    return parsed


def account_rows():
    for origin in ("BAIDU", "BAIDU_ACCOUNTS", "BAIDU_SUBMIT_ACCOUNTS"):
        data = os.getenv(origin, "").strip()
        if origin == "BAIDU" and data.startswith("["):
            if os.getenv("BAIDU_ACCOUNTS", "").strip():
                continue
            try:
                items = json.loads(data)
            except ValueError:
                yield origin, data
            else:
                yield from ((origin, json.dumps(item)) for item in items)
        else:
            yield from ((origin, line) for line in data.splitlines() if line.strip())
    for line in os.getenv("DAILY_ACCOUNTS", "").split("\n"):
        tag, delimiter, payload = line.strip().partition("|")
        if delimiter and tag.strip().upper() == "BAIDU":
            yield "DAILY_ACCOUNTS", payload.strip()


def migrated_config(item):
    options = json.loads(os.getenv("DAILY_OPTIONS") or "{}")
    if not isinstance(options, dict):
        raise ValueError("DAILY_OPTIONS 必须是对象")
    settings = options.get("BAIDU")
    if settings in (None, False, ""):
        settings = {}
    if not isinstance(settings, dict) or any(re.search(r"cookie|token|password|phone|url", key, re.I) for key in settings):
        raise ValueError("BAIDU 选项不得包含凭据或地址")
    config = {**settings, **item}
    if config.get("proxy") not in (None, False, ""):
        raise ValueError("BAIDU 聚合输入不支持代理")
    name = "max_retries" if "max_retries" in config else "times"
    value = config.get(name, 1)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value):
        value = int(value)
    if type(value) is not int or value < (0 if name == "max_retries" else 1):
        raise ValueError("BAIDU 提交次数设置无效")
    config["times"] = min(value + (name == "max_retries"), 5)
    return config


def setting(name, default, minimum, maximum):
    raw = os.getenv(name, str(default)).strip()
    number = int(raw)
    if not minimum <= number <= maximum:
        raise ValueError("数值设置超出范围")
    return number


def parse_account(line, origin):
    item = json.loads(line)
    if not isinstance(item, dict):
        raise ValueError("账号行必须为 JSON 对象")
    item = migrated_config(item) if origin == "DAILY_ACCOUNTS" else item
    public_url(item.get("data_url"))
    item["timeout"] = TIMEOUT
    item["batch_size"] = sys.maxsize
    default_times = 1
    if origin == "BAIDU_SUBMIT_ACCOUNTS":
        site, token = item.get("site"), item.get("token")
        if not isinstance(site, str) or not site.strip() or not isinstance(token, str) or not token.strip():
            raise ValueError("账号配置缺少 site 或 token")
        item["submit_url"] = "https://data.zz.baidu.com/urls?" + urllib.parse.urlencode(
            {"site": site.strip(), "token": token.strip()},
        )
        default_times = setting("BAIDU_SUBMIT_TIMES", 1, 1, 100) if "times" not in item else 1
        item["timeout"] = setting("BAIDU_HTTP_TIMEOUT", TIMEOUT, 3, 60)
        item["batch_size"] = SUBMIT_BATCH
    submit = public_url(item.get("submit_url"))
    if submit.hostname != "data.zz.baidu.com" or submit.path != "/urls":
        raise ValueError("提交地址必须为百度站点提交接口")
    query = urllib.parse.parse_qs(submit.query, keep_blank_values=True)
    if len(query.get("token", [])) != 1 or not query["token"][0] or len(query.get("site", [])) != 1 or not query["site"][0]:
        raise ValueError("提交地址缺少唯一的 site 或 token")
    site = urllib.parse.urlsplit(query["site"][0])
    if (site.scheme not in ("http", "https") or not site.hostname or site.username or site.password
            or site.query or site.fragment or any(char.isspace() for char in query["site"][0])):
        raise ValueError("site 必须为无凭据的站点地址")
    times = item.get("times", default_times)
    if type(times) is not int or not 1 <= times <= 100:
        raise ValueError("times 必须为 1 至 100 的整数")
    item["times"] = times
    item["site_host"] = site.hostname
    site_path = posixpath.normpath("/" + urllib.parse.unquote(site.path).lstrip("/")).rstrip("/")
    item["site_identity"] = (site.scheme, site.hostname, site.port or (443 if site.scheme == "https" else 80), site_path)
    item["migrated"] = origin == "DAILY_ACCOUNTS"
    return item

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_source_addresses(host):
    if not host or "." not in host or host.lower().rstrip(".").endswith((".local", ".localhost", ".internal", ".test", ".invalid")):
        raise ValueError("清单地址须使用公开 HTTPS 域名")
    addresses = tuple(dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)))
    if not addresses:
        raise ValueError("清单域名没有可用地址")
    for value in addresses:
        address = ipaddress.ip_address(value)
        if not address.is_global or address.is_multicast or address.is_reserved:
            raise ValueError("清单域名包含非公网地址")
    return addresses


def request(url, data=None, *, timeout=TIMEOUT, public_list=False):
    # 禁止重定向，避免将带 token 的提交地址转发到其他站点。
    headers = {"User-Agent": "Qinglong-Baidu-Submit/1.0"}
    if public_list:
        parsed = public_url(url)
        if data is not None:
            raise ValueError("清单下载只允许 GET")
        address = public_source_addresses(parsed.hostname)[0]
        connection = http.client.HTTPSConnection(parsed.hostname, 443, timeout=timeout)
        # 固定经核验的 IP；HTTPSConnection 仍用原域名校验证书及 SNI。
        connection._create_connection = lambda _, wait, source: socket.create_connection((address, 443), wait, source)
        try:
            route = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            connection.request("GET", route, headers=headers)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ValueError("清单 HTTP 状态不是 200")
                raw = response.read(MIGRATED_LIST_MAX_BYTES + 1)
                if len(raw) > MIGRATED_LIST_MAX_BYTES:
                    raise ValueError("清单超过大小限制")
                return raw
        finally:
            connection.close()
    opener = urllib.request.build_opener(NoRedirect())
    if data is not None:
        headers["Content-Type"] = "text/plain; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers)
    with opener.open(req, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError("HTTP 状态不是 200")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("响应超过大小限制")
        return raw


def fetch_payload(item):
    if item["migrated"]:
        raw = request(item["data_url"], timeout=item["timeout"], public_list=True)
    else:
        raw = request(item["data_url"], timeout=item["timeout"])
    urls = [line.strip() for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
    if not urls:
        raise ValueError("URL 清单为空")
    for url in urls:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme not in ("http", "https") or parsed.hostname != item["site_host"]
                or parsed.username or parsed.password or parsed.fragment or "\\" in url or any(c.isspace() for c in url)):
            raise ValueError("清单包含格式错误或非本站 URL")
        if item["migrated"]:
            scheme, _, port, scope = item["site_identity"]
            path = urllib.parse.unquote(parsed.path)
            normalized = posixpath.normpath("/" + path.lstrip("/"))
            if (parsed.scheme != scheme or (parsed.port or (443 if scheme == "https" else 80)) != port
                    or "\\" in path or (scope and normalized != scope and not normalized.startswith(scope + "/"))):
                raise ValueError("清单 URL 超出已配置站点的范围")
    return list(dict.fromkeys(urls))


def submit_once(item, payload, count):
    response = json.loads(request(item["submit_url"], payload, timeout=item["timeout"]))
    if not isinstance(response, dict) or "error" in response:
        raise ValueError("百度接口返回业务错误")
    success, remain = response.get("success"), response.get("remain")
    if type(success) is not int or not 0 <= success <= count or type(remain) is not int or remain < 0:
        raise ValueError("百度响应缺少有效 success 或 remain")
    if (item["migrated"] and success == 0 and remain > 0
            and set(response) <= {"success", "remain", "not_same_site", "not_valid"}
            and all(response.get(key) in (None, []) for key in ("not_same_site", "not_valid"))):
        return 0, remain
    if response.get("not_same_site") or response.get("not_valid") or success != count:
        raise ValueError("百度接口仅接受部分 URL 或拒绝了 URL")
    return success, remain


def notify(summary, dry, *, _ql_footer=""):
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    selectors = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if switch in ("0", "false", "no", "off"):
        return "已关闭"
    if switch in ("", "auto") and selectors is not None:
        names = (
            "ed0673d8c02fc410", "0acdab575fbc0e9e", "cbcac1d0442bb8ef",
            "baidu", "baidu.py", "scripts/baidu.py",
            "ck_baidu", "ck_baidu.py", "scripts/ck_baidu.py",
            "ck_baidu_url_submit", "ck_baidu_url_submit.py", "scripts/ck_baidu_url_submit.py",
        )
        patterns = [item for item in re.split(r"[,;\s]+", selectors.lower()) if item]
        if not any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns for name in names):
            return "已关闭"
    if dry:
        return "离线预演，已生成通知摘要，未调用通知网络"
    body = ((f"状态：{summary['status']}；账号总数：{summary['accounts']}；"
            f"成功：{summary['successfulAccounts']}；失败：{summary['failedAccounts']}；"
            f"子任务成功：{summary['steps']['success']}；失败：{summary['steps']['failed']}" + ("\n" + _ql_footer if _ql_footer else "")))
    # 通知在子进程执行，抑制通知模块输出并限制耗时，保留业务退出码。
    helper = '''import importlib.util, pathlib, sys
title, body, directory = sys.argv[1:]
try:
    from notify import send
except ImportError:
    send = None
    for root in ([directory] if directory else []) + ['/ql/data/scripts', '/ql/scripts']:
        path = pathlib.Path(root) / 'notify.py'
        if path.is_file():
            spec = importlib.util.spec_from_file_location('ql_notify', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            send = module.send
            break
if send is None:
    sys.exit(2)
send(title, body)
'''
    try:
        env = os.environ.copy()
        for name in ("BAIDU", "BAIDU_ACCOUNTS", "BAIDU_SUBMIT_ACCOUNTS", "DAILY_ACCOUNTS", "DAILY_OPTIONS"):
            env.pop(name, None)
        result = subprocess.run([sys.executable, "-c", helper, TITLE, body, os.getenv("QINGLONG_NOTIFY_DIR", "")],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, check=False, env=env)
        return "已发送" if result.returncode == 0 else "不可用或发送失败（业务退出码不变）"
    except Exception:
        return "发送失败或超时（业务退出码不变）"


def main():
    begin = time.monotonic()
    global_dry = os.getenv("BAIDU_DRY_RUN", "0").lower() in ("1", "true", "yes", "on")
    daily_dry = os.getenv("DAILY_DRY_RUN") == "1"
    lines = list(account_rows())
    dry = global_dry or (daily_dry and bool(lines) and all(origin == "DAILY_ACCOUNTS" for origin, _ in lines))
    seen_lists = set()
    seen_urls = {}
    log(f"========== {TITLE} ==========")
    log(f"开始时间：{datetime.datetime.now().isoformat(timespec='seconds')}；模式：{'离线预演' if dry else '实际提交'}；账号数：{len(lines)}")
    summary = {"accounts": len(lines), "successfulAccounts": 0, "failedAccounts": 0, "configurationErrors": 0, "duplicateConfigurations": 0,
               "dryRun": dry, "steps": {"total": 0, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}}
    if not lines:
        log("❌ 配置错误：请设置 BAIDU、BAIDU_ACCOUNTS、BAIDU_SUBMIT_ACCOUNTS 或 DAILY_ACCOUNTS 的 BAIDU 行")
    for index, (origin, line) in enumerate(lines, 1):
        account_dry = global_dry or (origin == "DAILY_ACCOUNTS" and daily_dry)
        account_start = time.monotonic()
        stats = {"total": 1, "success": 0, "alreadyComplete": 0, "skipped": 0, "failed": 0}
        stage = time.monotonic()
        log(f"账号 {index} / 阶段 1：校验参数")
        good = True
        try:
            item = parse_account(line, origin)
            log(f"站点地址：{item['site_host']}")
            log(f"✅ 参数校验完成；耗时 {time.monotonic()-stage:.2f} 秒")
            list_identity = (item["site_identity"], item["data_url"])
            if list_identity in seen_lists:
                summary["duplicateConfigurations"] += 1
                summary["steps"]["total"] += 1
                summary["steps"]["skipped"] += 1
                log(f"账号 {index}：同站点同清单已由前一条配置处理")
                continue
            seen_lists.add(list_identity)
        except Exception:
            log(f"❌ 参数无效：检查 JSON、HTTPS 接口、site、token 和 times；耗时 {time.monotonic()-stage:.2f} 秒")
            stats["failed"] += 1
            summary["configurationErrors"] += 1
            good = False
        if good:
            stats["success"] += 1
            stage = time.monotonic()
            stats["total"] += 1
            log(f"账号 {index} / 阶段 2：读取本站 URL 清单")
            try:
                if account_dry:
                    log("⏭️ 离线预演：不读取清单、不调用百度、不消耗配额")
                    stats["skipped"] += 1
                else:
                    urls = fetch_payload(item)
                    previous = seen_urls.setdefault(item["site_identity"], set())
                    urls = [url for url in urls if url not in previous]
                    previous.update(urls)
                    log(f"✅ 清单校验完成：本轮未处理 URL {len(urls)} 条")
                    stats["success"] += 1
            except Exception:
                log("❌ 清单获取或校验失败（未输出地址、凭据或原始响应）")
                stats["failed"] += 1
                good = False
            log(f"阶段 2 耗时：{time.monotonic()-stage:.2f} 秒")
        if good:
            total_success, remain, submit_successes, submit_failures = 0, None, 0, 0
            for attempt in range(item["times"]):
                stage = time.monotonic()
                stats["total"] += 1
                log(f"账号 {index} / 阶段 {attempt+3}：提交 {attempt+1}/{item['times']}")
                if account_dry:
                    stats["skipped"] += 1
                    log("⏭️ DRY_RUN_OK：提交阶段已离线预演")
                else:
                    try:
                        if not urls:
                            stats["skipped"] += 1
                            log("⏭️ 清单 URL 本轮已处理")
                            continue
                        for offset in range(0, len(urls), item["batch_size"]):
                            batch = urls[offset:offset + item["batch_size"]]
                            accepted, remain = submit_once(item, "\n".join(batch).encode("utf-8"), len(batch))
                            total_success += accepted
                            if accepted:
                                log(f"✅ 百度确认提交成功：{accepted} 条；剩余条数：{remain}")
                        if item["migrated"] and not total_success:
                            if attempt + 1 < item["times"]:
                                stats["skipped"] += 1
                                log("⏭️ 百度明确确认零条入库，配额仍可用，允许下一次尝试")
                                time.sleep(1)
                                continue
                            raise ValueError("百度未确认任何 URL 入库")
                        submit_successes += 1
                        stats["success"] += 1
                    except Exception:
                        submit_failures += 1
                        stats["failed"] += 1
                        good = False
                        log("❌ 提交失败或业务结果未完整确认；停止本站后续重复提交，避免重复副作用")
                log(f"阶段 {attempt+3} 耗时：{time.monotonic()-stage:.2f} 秒")
                if not good or (item["migrated"] and not account_dry and total_success):
                    remaining = item["times"] - attempt - 1
                    stats["total"] += remaining
                    stats["skipped"] += remaining
                    break
            log(f"账号 {index}：成功条数 {total_success}；剩余条数 {remain if remain is not None else '未查询'}；成功次数 {submit_successes}；失败次数 {submit_failures}")
        summary["successfulAccounts" if good else "failedAccounts"] += 1
        for key in stats:
            summary["steps"][key] += stats[key]
        log(f"账号 {index} 统计：总任务 {stats['total']}，成功 {stats['success']}，已完成 {stats['alreadyComplete']}，跳过 {stats['skipped']}，失败 {stats['failed']}；耗时 {time.monotonic()-account_start:.2f} 秒")
    failed = not lines or summary["failedAccounts"] > 0
    summary["status"] = "configuration-error" if not lines or summary["configurationErrors"] == len(lines) else ("partial-failure" if failed and summary["successfulAccounts"] else "failure" if failed else "dry-run" if dry else "success")
    _ql_run_footer, _ = random_text(dry_run=dry, timeout=3.0)
    summary["notification"] = notify(summary, dry, _ql_footer=_ql_run_footer)
    summary["durationSeconds"] = round(time.monotonic() - begin, 2)
    summary["finishedAt"] = datetime.datetime.now().isoformat(timespec="seconds")
    log("----------------------------------------")
    log(f"任务统计：账号 {summary['accounts']}；成功 {summary['successfulAccounts']}；失败 {summary['failedAccounts']}；子任务 {json.dumps(summary['steps'], ensure_ascii=False)}")
    log(f"完成时间：{summary['finishedAt']}；总耗时 {summary['durationSeconds']} 秒；通知：{summary['notification']}；最终状态：{summary['status']}")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(_ql_run_footer, flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
