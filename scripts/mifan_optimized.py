#!/usr/bin/env python3
# name: 米饭APP日常维护
# cron: 59 0 * * *
# 上游: eggv/MeeFan-DailyCheckIn, mifan_optimized.py
# 来源提交: dd3668c8b870fe172ac97bcf96055ddcfceb6d49; 许可: MIT
# 原文件未包含额外版权或许可声明。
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
"""米饭APP独立维护脚本（Python 3.9+，仅标准库）。
MIFAN_ACCOUNTS 必填：每行 用户名|密码，只在第一个 | 分割。
账号密码在米饭APP/https://mifan.61.com 的本人账户注册或密码设置处获取。
兼容 MIFAN_USER / MIFAN_PASSWORD：逐行对应。归一登录名并按可确认的官方 UID 去重。
MIFAN_TASKS=sign 默认只签到；可选 sign,like,comment,repair，以逗号组合。
ENABLE_REPAIR=true 兼容开启补签（可能消耗资源）；点赞、评论必须显式选择。
MIFAN_DRY_RUN=1 完全断网预演，不加载通知模块、不创建进度文件。
评论保留 MIFAN_LOCAL_TEXT 的明确正文；留空才使用共享随机文案。
旧 AI_PROVIDER、MOONSHOT_API_KEY、DEEPSEEK_API_KEY 不再用于自动发布，避免
额外付费及将动态内容发送第三方；公开评论遵从任务指定的一言/本地策略。
MIFAN_STATE_DIR 默认为脚本旁 .mifan-state，按账号哈希隔离进度。
QINGLONG_NOTIFY 默认 1；设为 0/false/no/off 关闭。通知失败不改变业务退出码。
"""
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

BASE = 'https://mifan.61.com/api/v1/'
URLS = {'login': 'login', 'logout': 'logout', 'profile': 'profile',
        'sign': 'event/dailysign/', 'feed': 'feed',
        'comment': 'article/comment', 'recent': 'event/dailysign/recent',
        'repair': 'event/dailysign/complement'}
LOCAL = ['不错！', '学习到了！', '给力👍', '有意思！', '太棒了！', '好厉害呀！',
         '赞一个！', '收藏了～', '这个好！', '谢谢分享！', '确实如此！', '学到了！',
         '哈哈不错', '支持一下！']
OFF = {'0', 'false', 'no', 'off'}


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


def enabled(name, default='0'):
    return os.getenv(name, default).strip().lower() not in OFF | {''}


def log(message):
    print(f'[{datetime.now():%H:%M:%S}] {message}', flush=True)


class TaskError(Exception):
    pass


class ServiceStop(TaskError):
    pass


def protective_status(status):
    return str(status) in {"401", "403", "423", "429", "451"} or str(status) in {
        "301", "302", "303", "307", "308",
    }


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # 避免凭据随重定向发往其他地址。
        return None


def http(url, method='POST', headers=None, data=None, timeout=15, limit=1048576):
    if enabled('MIFAN_DRY_RUN'):
        raise TaskError('预演禁止网络请求')
    body = None if data is None else urllib.parse.urlencode(data).encode()
    request = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            if protective_status(response.status):
                raise ServiceStop("服务要求登录、验证或限流，停止后续业务请求")
            if response.status != 200:
                raise TaskError('HTTP 状态异常')
            raw = response.read(limit + 1)
        if len(raw) > limit:
            raise TaskError('响应过大')
        if raw.lstrip().lower().startswith((b"<!doctype html", b"<html")):
            raise ServiceStop("服务返回验证页面，停止后续业务请求")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TaskError('响应结构异常')
        message = str(result.get("msg") or result.get("message") or "").lower()
        if protective_status(result.get("code")) or any(marker in message for marker in (
            "请先验证", "安全验证", "请完成验证", "请求过于频繁", "限流", "风控",
            "verification required", "too many requests", "challenge required",
        )):
            raise ServiceStop("服务要求验证或限流，停止后续业务请求")
        return result
    except urllib.error.HTTPError as error:
        if protective_status(error.code):
            raise ServiceStop("服务要求登录、验证或限流，停止后续业务请求") from None
        raise TaskError('HTTP 状态异常') from None
    except TaskError:
        raise
    except Exception:
        # 异常可能含请求地址、服务端内容或认证信息，禁止直接输出。
        raise TaskError('网络、超时或 JSON 解析失败') from None


def verified(result):
    if result.get('code') != 200:
        raise TaskError('业务码未确认成功')
    return result


def normalized(value):
    return re.sub(r'\s+', ' ', value).strip() if isinstance(value, str) else ''


def explicit_comment_text():
    text = os.getenv("MIFAN_LOCAL_TEXT", "")
    if text and (not text.strip() or len(text) > 280):
        raise TaskError("MIFAN_LOCAL_TEXT 需要有正文且最多 280 字")
    return text


def public_text():
    return explicit_comment_text() or random_text(LOCAL)[0]



class Account:
    def __init__(self, index, user, password, tasks, dry):
        self.index, self.user, self.password = index, user, password
        self.tasks, self.dry, self.token = tasks, dry, ''
        self.counts = dict(success=0, alreadyComplete=0, skipped=0, failed=0)
        self.stage_number = 0
        self.service_stopped = False
        self.provider_uid = None
        self.duplicate_account = False
        self.state_path = Path(os.getenv('MIFAN_STATE_DIR', str(Path(__file__).resolve().parent / '.mifan-state'))) / (hashlib.sha256(user.encode()).hexdigest() + '.json')
        self.state = {'liked': [], 'commented': [], 'offset': -1}

    def request(self, action, data=None, method='POST'):
        path = URLS.get(action, action)
        headers = {'User-Agent': 'Mozilla/5.0', 'X-Requested-With': 'XMLHttpRequest',
                   'Referer': 'https://mifan.61.com/dist/', 'Origin': 'https://mifan.61.com',
                   'Content-Type': 'application/x-www-form-urlencoded'}
        if self.token:
            headers['Authorization'] = self.token
        return http(BASE + path, method, headers, data)

    def login(self):
        result = verified(self.request('login', {'gid': 689, 'uid': self.user,
                          'password': hashlib.md5(self.password.encode()).hexdigest(),
                          'tad': '', 'encrypt': 'true'}))
        token = result.get('token')
        if not isinstance(token, str) or not token:
            raise TaskError('登录成功响应缺少 Token')
        self.token = token
        return 'success'

    def profile(self):
        result = self.request('profile')
        # 原接口返回顶层 gold/nickname；出现业务码时仍必须验证。
        if 'code' in result:
            verified(result)
        gold = result.get('gold')
        if isinstance(gold, bool) or not isinstance(gold, (int, float)) or gold < 0:
            raise TaskError('余额响应未确认有效')
        uid = result.get('uid')
        if (type(uid) is int and uid >= 0) or (isinstance(uid, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', uid)):
            self.provider_uid = str(uid)
            log(f'账号 {self.index}：官方身份已核对')
        log(f'米粒余额：{gold}')
        return 'success'

    def sign(self):
        result = self.request('sign')
        if result.get('data') == '已签到':
            return 'alreadyComplete'
        verified(result)
        return 'success'

    def feed(self, count, offset=-1):
        result = self.request('feed', {'type': 'latest', 'offset': offset, 'count': count,
                                      'start_time': 0, 'end_time': 0, 'tag_id': 'undefined',
                                      'timestamp': int(time.time())})
        if 'code' in result:
            verified(result)
        data = result.get('data')
        if not isinstance(data, dict) or not isinstance(data.get('current_page'), list):
            raise TaskError('动态流响应结构异常')
        items = []
        for item in data['current_page']:
            if not isinstance(item, dict) or item.get('cmd_id') != 7003:
                continue
            entry = item.get('data')
            if not isinstance(entry, dict):
                raise TaskError('文章响应结构异常')
            aid = str(entry.get('article_id', ''))
            if not aid.isdigit() or int(aid) <= 0:
                raise TaskError('文章标识无效')
            items.append((aid, bool(normalized(entry.get('text')))))
        return items, data.get('next_offset', -1)

    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.state), encoding='utf-8')
        temporary.replace(self.state_path)

    def like(self):
        items, _ = self.feed(20)
        selected = [aid for aid, _ in items if aid not in self.state['liked']][:20]
        if not selected:
            return 'skipped'
        failures = 0
        for aid in selected:
            try:
                verified(self.request(f'article/likes/{aid}/'))
                self.state['liked'].append(aid)
                self.save()
                log(f'✅ 点赞文章 {aid}，进度已保存')
            except ServiceStop:
                raise
            except (TaskError, OSError):
                failures += 1
                log(f'❌ 点赞文章 {aid} 未确认成功')
            time.sleep(random.uniform(3, 10))
        if failures:
            raise TaskError(f'点赞失败 {failures} 次')
        return 'success'

    def comment(self):
        items, offset = self.feed(15, self.state['offset'])
        selected = [aid for aid, has_text in items if has_text and aid not in self.state['commented']][:10]
        if not selected:
            return 'skipped'
        failures = 0
        for aid in selected:
            try:
                result = verified(self.request('comment', {'comment_article_id': aid,
                                  'post_text': public_text(), 'post_atcount': 0}))
                if not result.get('data'):
                    raise TaskError('评论结果未确认')
                self.state['commented'].append(aid)
                self.save()
                log(f'✅ 评论文章 {aid}，进度已保存')
                if result.get('gold') == -1:
                    log('⏭️ 官方返回无米粒奖励，停止后续评论')
                    break
                time.sleep(random.uniform(30, 60))
            except ServiceStop:
                raise
            except (TaskError, OSError):
                failures += 1
                log(f'❌ 评论文章 {aid} 未确认成功')
        if failures:
            raise TaskError(f'评论失败 {failures} 次；保留游标以便下次重试')
        # 达到数量上限时不跳过当前页剩余文章。
        if len(selected) < 10:
            self.state['offset'] = offset
            self.save()
        return 'success'

    def repair(self):
        result = self.request('recent', method='GET')
        if 'code' in result:
            verified(result)
        days = result.get('data')
        if not isinstance(days, list):
            raise TaskError('补签日期响应结构异常')
        failures, done = 0, 0
        for day in days:
            if not isinstance(day, dict) or len(day) != 1:
                raise TaskError('补签日期结构异常')
            date, status = next(iter(day.items()))
            if status != 0:
                continue
            if not isinstance(date, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                raise TaskError('补签日期无效')
            try:
                verified(self.request('repair', {'complement_date': date}))
                done += 1
                log(f'✅ 补签 {date}')
            except ServiceStop:
                raise
            except TaskError:
                failures += 1
                log(f'❌ 补签 {date} 未确认成功')
            time.sleep(3)
        if failures:
            raise TaskError(f'补签失败 {failures} 次')
        return 'success' if done else 'alreadyComplete'

    def logout(self):
        verified(self.request('logout'))
        self.token = ''
        return 'success'

    def stage(self, label, function):
        self.stage_number += 1
        start = time.monotonic()
        log(f'账号 {self.index} 阶段 {self.stage_number}：{label}')
        try:
            if self.service_stopped:
                status, detail = 'skipped', '⏭️ 服务保护已触发，未发起请求'
            elif self.dry:
                status, detail = 'success', '预演通过（未发送请求）'
            else:
                status = function()
                detail = {'success': '✅ 成功', 'alreadyComplete': '☑️ 已完成', 'skipped': '⏭️ 无待处理项'}[status]
            self.counts[status] += 1
            log(f'{detail}；耗时 {time.monotonic()-start:.2f}秒')
            return True
        except Exception as exc:
            self.service_stopped = isinstance(exc, ServiceStop)
            self.counts['failed'] += 1
            message = str(exc) if isinstance(exc, TaskError) else '本地进度或响应处理失败'
            log(f'❌ {message}；耗时 {time.monotonic()-start:.2f}秒')
            return False

    def run(self, seen_provider_ids):
        start = time.monotonic()
        if self.dry:
            log(f'账号 {self.index}：凭据格式有效；预演不读写进度，不执行公开操作')
        elif self.state_path.exists():
            try:
                state = json.loads(self.state_path.read_text(encoding='utf-8'))
                if not isinstance(state, dict) or not all(isinstance(state.get(k), list) for k in ('liked', 'commented')):
                    raise ValueError()
                self.state.update(state)
            except Exception:
                self.stage('加载进度', lambda: (_ for _ in ()).throw(TaskError('进度损坏，停止账号以避免重复公开操作')))
                return self.result(start)
        if self.stage('登录', self.login):
            try:
                self.stage('任务前余额与身份', self.profile)
                if self.provider_uid is not None:
                    if self.provider_uid in seen_provider_ids:
                        self.duplicate_account = True
                        self.counts['skipped'] += len(self.tasks)
                        log(f'⏭️ 账号 {self.index} 与已检查的服务账号一致，跳过重复任务')
                    else:
                        seen_provider_ids.add(self.provider_uid)
                if not self.duplicate_account:
                    for action in self.tasks:
                        self.stage({'sign':'每日签到', 'like':'动态点赞', 'comment':'公开评论', 'repair':'补签'}[action], getattr(self, action))
                    self.stage('任务后余额与身份', self.profile)
            finally:
                self.stage('登出', self.logout)
        return self.result(start)

    def result(self, start):
        result = {'account': self.index, 'status': self.counts['failed'] == 0 and not self.duplicate_account,
                  'duplicate': self.duplicate_account and self.counts['failed'] == 0,
                  **self.counts, 'total': sum(self.counts.values()), 'seconds': round(time.monotonic()-start, 2)}
        log(f'账号 {self.index} 统计：总任务 {result["total"]}，成功 {result["success"]}，已完成 {result["alreadyComplete"]}，跳过 {result["skipped"]}，失败 {result["failed"]}，耗时 {result["seconds"]}秒')
        return result


def accounts():
    merged = {}
    for line in os.getenv('MIFAN_ACCOUNTS', '').splitlines():
        if not line.strip():
            continue
        user, separator, password = line.partition('|')
        if not separator or not user.strip() or not password:
            raise TaskError('MIFAN_ACCOUNTS 每行必须为用户名|密码')
        merged.setdefault(user.strip(), password)

    users = [line.strip() for line in os.getenv('MIFAN_USER', '').splitlines() if line.strip()]
    passwords = [line for line in os.getenv('MIFAN_PASSWORD', '').splitlines() if line.strip()]
    if users or passwords:
        if len(users) == len(passwords):
            for name, password in zip(users, passwords):
                merged.setdefault(name, password)
        elif merged:
            log('⚠️ 旧账号变量行数不匹配，已跳过旧配置')
        else:
            raise TaskError('MIFAN_USER 与 MIFAN_PASSWORD 必须逐行对应')

    if not merged:
        raise TaskError('请设置 MIFAN_ACCOUNTS；兼容变量必须每行对应且数量一致')
    return list(merged.items())


def notify(body, dry):
    if not enabled('QINGLONG_NOTIFY', '1'):
        return '已关闭'
    if dry:
        log('通知预演：摘要已准备，不加载通知模块或联网')
        return '预演'
    # 通知模块为可选青龙集成，业务逻辑无外部文件依赖。
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            from notify import send
            send('米饭APP日常维护', body)
            return '已发送'
        except Exception:
            pass
        roots = [os.getenv('QINGLONG_NOTIFY_DIR', ''), '/ql/data/scripts', '/ql/scripts']
        for root in filter(None, roots):
            path = Path(root) / 'notify.py'
            if path.is_file():
                try:
                    spec = importlib.util.spec_from_file_location('mifan_ql_notify', path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    module.send('米饭APP日常维护', body)
                    return '已发送'
                except Exception:
                    pass
            js = Path(root) / 'sendNotify.js'
            if js.is_file():
                try:
                    subprocess.run(['node', '-e', 'require(process.argv[1]).sendNotify(process.argv[2],process.argv[3]).catch(()=>process.exit(1))', str(js), '米饭APP日常维护', body], check=True, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return '已发送'
                except Exception:
                    pass
    return '不可用或发送失败（不影响业务退出码）'


def main():
    start, dry = time.monotonic(), enabled('MIFAN_DRY_RUN')
    log('🍚 米饭APP日常维护')
    log(f'开始时间：{datetime.now():%Y-%m-%d %H:%M:%S}；模式：{"断网预演" if dry else "正式执行"}')
    results, total, config_error = [], 0, False
    service_stopped = False
    try:
        pairs = accounts()
        total = len(pairs)
        tasks = list(dict.fromkeys(x.strip() for x in os.getenv('MIFAN_TASKS', 'sign').split(',') if x.strip()))
        if enabled('ENABLE_REPAIR') and 'repair' not in tasks:
            tasks.append('repair')
        if not tasks or any(x not in {'sign', 'like', 'comment', 'repair'} for x in tasks):
            raise TaskError('MIFAN_TASKS 仅允许 sign,like,comment,repair')
        if 'comment' in tasks:
            explicit_comment_text()
        log(f'账号总数：{total}；任务：{",".join(tasks)}')
        seen_provider_ids = set()
        for index, (user, password) in enumerate(pairs, 1):
            account = Account(index, user, password, tasks, dry)
            results.append(account.run(seen_provider_ids))
            if account.service_stopped:
                service_stopped = True
                log(f'⏭️ 服务保护已触发，跳过剩余 {total - index} 个账号')
                break
    except TaskError as exc:
        config_error = True
        log(f'❌ 配置错误：{exc}')
        log(f'账号总数：{total}')
    success = sum(result['status'] for result in results)
    duplicate_accounts = sum(result['duplicate'] for result in results)
    failed = total if config_error else len(results) - success - duplicate_accounts
    skipped_accounts = 0 if config_error else total - len(results) + duplicate_accounts
    status = 'configuration-error' if config_error else ('dry-run' if dry and not failed else 'success' if not failed else 'partial-failure' if success else 'failure')
    exit_code = 1 if config_error or failed else 0
    body = f'状态：{status}\n账号总数：{total}\n成功：{success}\n失败：{failed}\n跳过：{skipped_accounts}\n配置错误：{int(config_error)}'
    footer, _ = random_text(dry_run=dry or config_error or service_stopped, timeout=3.0)
    notification = notify(f"{body}\n{footer}", dry)
    log('------------------------------------------------')
    log(body.replace('\n', '；'))
    counters = {key: sum(r[key] for r in results) for key in ('total', 'success', 'alreadyComplete', 'skipped', 'failed')}
    log(f'子任务统计：{json.dumps(counters, ensure_ascii=False)}')
    log(f'通知状态：{notification}；总耗时：{time.monotonic()-start:.2f}秒')
    log(f'完成时间：{datetime.now():%Y-%m-%d %H:%M:%S}；最终状态：{status}')
    summary = {'status': status, 'accounts': total, 'success': success, 'failed': failed, 'skippedAccounts': skipped_accounts,
               'configurationError': config_error, 'results': results, 'tasks': counters,
               'notification': notification, 'exitCode': exit_code}
    print('TASK_SUMMARY=' + json.dumps(summary, ensure_ascii=False, separators=(',', ':')))
    print(footer, flush=True)
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
