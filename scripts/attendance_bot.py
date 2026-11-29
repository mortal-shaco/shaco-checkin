#!/usr/bin/env python3
# name: hadirIn 群考勤提醒
# cron: 0,30 * * * *
# SPDX-License-Identifier: MIT
# 上游：iggusti/hadirIn，attendance_bot.py（33d35f1bfeebe58d1a7365f82186a54842337f2c）。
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
        _ql_notify_identities = ('5913cf8b9b4b763e', 'scripts/attendance_bot.py', 'attendance_bot.py', 'attendance_bot')
        _ql_notify_enabled = any(
            _ql_notify_fnmatch.fnmatch(identity, selector)
            for selector in _ql_notify_selectors
            for identity in _ql_notify_identities
        )
    _ql_notify_os.environ["QINGLONG_NOTIFY"] = "1" if _ql_notify_enabled else "0"
# qinglong-notification-policy: end
import datetime as dt
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

TITLE = "hadirIn 群考勤提醒"
CATALOG_ID = "5913cf8b9b4b763e"
WIB = dt.timezone(dt.timedelta(hours=7), "WIB")
START, END = dt.time(16, 30), dt.time(21, 30)
SLOT_SECONDS = 30 * 60
PEOPLE = ("Ilham", "Nia")
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
LEGACY = ("BOT_TOKEN", "CHAT_ID", "ILHAM_ID", "NIA_ID", "NIA_ID_2")
ACCOUNT_SECRETS = ("HADIRIN_ACCOUNTS", *LEGACY, "GH_TOKEN", "REPO")


class TaskError(Exception):
    """The message contains only a fixed diagnostic or a numeric HTTP status."""


class Rejected(TaskError):
    """Telegram explicitly rejected the operation."""


@dataclass
class Account:
    token: str
    chat: int
    participants: dict


def enabled(name):
    return os.getenv(name, "").strip().lower() in ENABLED


def log(message):
    print(f"[{dt.datetime.now(WIB):%H:%M:%S}] {message}", flush=True)


def account_rows():
    raw = os.getenv("HADIRIN_ACCOUNTS", "")
    if raw.strip():
        rows = []
        for line in raw.splitlines():
            if line.strip():
                fields, _, token = line.partition("|")
                rows.append((token.strip(), [field.strip() for field in fields.split(",")]))
        return rows
    if any(os.getenv(key) for key in LEGACY):
        return [(os.getenv(LEGACY[0], "").strip(), [os.getenv(key, "").strip() for key in LEGACY[1:]])]
    return []


def parse_account(token, fields):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise TaskError("机器人令牌格式无效")
    if len(fields) not in (3, 4):
        raise TaskError("账号行应包含群编号和两位成员编号，可追加 Nia 的备用编号")
    try:
        chat, ilham, nia = map(int, fields[:3])
        alternate = int(fields[3] or 0) if len(fields) == 4 else 0
    except ValueError:
        raise TaskError("群编号和成员编号必须是整数") from None
    if not chat or ilham <= 0 or nia <= 0 or alternate < 0 or ilham in (nia, alternate):
        raise TaskError("群编号不可为零，两位成员的编号须为不同的正整数")
    participants = {ilham: PEOPLE[0], nia: PEOPLE[1]}
    if alternate:
        participants[alternate] = PEOPLE[1]
    return Account(token, chat, participants)


class DenyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Telegram:
    def __init__(self, token):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.http = urllib.request.build_opener(DenyRedirects())

    @staticmethod
    def read_response(stream):
        raw = stream.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise TaskError("Telegram 响应超过大小上限")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TaskError("Telegram 响应格式无效")
        return data

    def call(self, method, fields):
        request = urllib.request.Request(
            self.base + method, data=urllib.parse.urlencode(fields).encode(), method="POST"
        )
        for attempt in range(4):
            try:
                with self.http.open(request, timeout=30) as response:
                    status = response.status
                    data = self.read_response(response)
            except urllib.error.HTTPError as error:
                status = error.code
                with error:
                    if not 400 <= status < 500 or status == 408:
                        raise TaskError(f"Telegram HTTP {status}，请求结果无法确认") from None
                    try:
                        data = self.read_response(error)
                    except (TaskError, OSError, ValueError):
                        data = {}
            except (OSError, ValueError):
                raise TaskError("Telegram 连接失败、超时或返回无效数据") from None

            code = data.get("error_code")
            if status == 429 or (data.get("ok") is False and code == 429):
                if attempt == 3:
                    raise Rejected("Telegram 限流，已用完重试次数")
                parameters = data.get("parameters")
                delay = parameters.get("retry_after", 5) if isinstance(parameters, dict) else 5
                if type(delay) is not int:
                    delay = 5
                log("⚠️ Telegram 限流，等待后重试")
                time.sleep(min(max(delay + 1, 1), 30))
                continue
            if 200 <= status < 300 and data.get("ok") is True and "result" in data:
                return data["result"]
            if 400 <= status < 500 or (
                data.get("ok") is False and type(code) is int and 400 <= code < 500 and code != 408
            ):
                raise Rejected(f"Telegram 拒绝请求（错误码 {code if type(code) is int else status}）")
            raise TaskError("Telegram 未确认业务成功")


class OfflineTelegram:
    """Exercise the same request and decision paths with fixed, local responses."""

    def __init__(self, account):
        self.account = account
        self.updates = []
        self.sent = []

    def call(self, method, fields):
        if method == "getUpdates":
            return self.updates
        if method == "sendMessage" and fields["chat_id"] == self.account.chat:
            self.sent.append(fields["text"])
            return {"message_id": len(self.sent), "chat": {"id": self.account.chat}}
        raise TaskError("离线模拟收到未知请求")


def new_day(now, offset):
    return {"date": now.date().isoformat(), "offset": offset, "replied": [], "last_sent": 0,
            "last_slot": -1, "thanked": False, "pending": None}


@contextmanager
def local_state(account):
    configured = os.getenv("HADIRIN_STATE_DIR")
    root = Path(configured).expanduser() if configured else (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "hadirin"
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    bot_key = hashlib.sha256(account.token.encode()).hexdigest()
    state_key = hashlib.sha256(f"{bot_key}|{account.chat}".encode()).hexdigest()
    state_path = root / f"{state_key}.json"
    with (root / f"{bot_key}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise TaskError("同一机器人已有任务运行") from None
        try:
            with state_path.open(encoding="utf-8") as source:
                state = json.load(source)
        except FileNotFoundError:
            state = None
        except ValueError:
            raise TaskError("本地状态无效，已停止该账号") from None
        if state is not None:
            validate_state(state)
        yield state, lambda value: write_state(state_path, value)


def validate_state(state):
    if not isinstance(state, dict):
        raise TaskError("本地状态无效，已停止该账号")
    pending = state.get("pending")
    if (
        not isinstance(state.get("date"), str)
        or type(state.get("offset")) is not int or state["offset"] < 0
        or not isinstance(state.get("replied"), list)
        or any(name not in PEOPLE for name in state["replied"])
        or type(state.get("last_slot")) is not int
        or type(state.get("thanked")) is not bool
        or pending is not None and (
            not isinstance(pending, dict) or pending.get("action") not in ("reminder", "thanks")
            or type(pending.get("slot")) is not int
        )
    ):
        raise TaskError("本地状态无效，已停止该账号")


def write_state(path, state):
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as target:
            temp_path = Path(target.name)
            json.dump(state, target, ensure_ascii=False, allow_nan=False)
            target.flush()
            os.fsync(target.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def public_identity(user, account):
    first, last = user.get("first_name"), user.get("last_name")
    name = " ".join(part for part in (first, last) if isinstance(part, str) and part)
    for value in (user.get("username"), name):
        if (
            isinstance(value, str) and value and value.isprintable()
            and account.token not in value
            and not re.search(r"(?:\+?\d[ ().-]*){7,}", value)
        ):
            return value
    return ""


def collect_replies(api, account, state, now, save, show_identities):
    day_start = dt.datetime.combine(now.date(), START, tzinfo=WIB).timestamp()
    update_count = 0
    for _ in range(10):
        offset = state["offset"]
        updates = api.call("getUpdates", {"offset": offset})
        if not isinstance(updates, list) or len(updates) > 100:
            raise TaskError("Telegram 更新列表格式无效")
        for item in updates:
            if not isinstance(item, dict) or type(item.get("update_id")) is not int or item["update_id"] < offset:
                raise TaskError("Telegram 更新编号无效")
            message = item.get("message") or item.get("edited_message")
            if message is None:
                continue
            if not isinstance(message, dict) or not isinstance(message.get("chat"), dict):
                raise TaskError("Telegram 群消息格式无效")
            if message["chat"].get("id") != account.chat:
                continue
            sender = message.get("from")
            if sender is None:
                continue  # Telegram also supports messages from anonymous group admins.
            if not isinstance(sender, dict) or type(sender.get("id")) is not int or type(message.get("date")) is not int:
                raise TaskError("Telegram 回复信息格式无效")
            name = account.participants.get(sender["id"])
            if sender.get("is_bot") or not name or message["date"] < day_start or name in state["replied"]:
                continue
            state["replied"].append(name)
            identity = public_identity(sender, account) if show_identities else ""
            log(f"✅ 已确认 {name} 回复" + (f"（{identity}）" if identity else ""))
        if updates:
            state["offset"] = max(item["update_id"] for item in updates) + 1
            save(state)  # Save replies before advancing Telegram's acknowledged offset.
            update_count += len(updates)
        if len(updates) < 100:
            return update_count
    raise TaskError("Telegram 仍有待处理更新，本轮暂缓发送")


def send_attendance(api, account, state, now, first_run, force, save, show_identities):
    missing = [name for name in PEOPLE if name not in state["replied"]]
    slot = int(now.timestamp() // SLOT_SECONDS)
    saved = state.get("pending")
    if saved and (saved["action"] == "thanks" or saved["slot"] >= slot):
        raise TaskError("上次群消息结果无法确认，本轮暂缓重发")
    if not missing:
        if state["thanked"]:
            return "alreadyComplete", "两位成员已回复，已发送过致谢", False
        action = "thanks"
        message = "✅ Both check-ins confirmed.\nThank you, Ilham and Nia — have a productive day."
    elif slot <= state["last_slot"] and not force:
        return "alreadyComplete", "当前半小时时段已发送提醒", False
    else:
        action = "reminder"
        who = ", ".join(missing)
        if first_run:
            message = f"⏰ Attendance reminder 16:30 WIB\n\nHave you checked in today, {who}?\nReply in the group ✅"
        else:
            message = f"⏰ Attendance reminder\n\nStill no reply from: {who}.\nHave you checked in? Reply in the group ✅"

    state["pending"] = {"action": action, "slot": slot}
    save(state)
    try:
        result = api.call("sendMessage", {"chat_id": account.chat, "text": message})
    except Rejected:
        state["pending"] = None
        save(state)
        raise
    if (
        not isinstance(result, dict) or type(result.get("message_id")) is not int
        or result["message_id"] <= 0 or not isinstance(result.get("chat"), dict)
        or result["chat"].get("id") != account.chat
    ):
        raise TaskError("Telegram 未确认群消息送达")
    state["pending"] = None
    state["last_sent"] = now.timestamp()
    state["last_slot"] = slot
    if action == "thanks":
        state["thanked"] = True
    save(state)
    sender = result.get("from")
    identity = public_identity(sender, account) if show_identities and isinstance(sender, dict) else ""
    detail = "群内致谢已确认" if action == "thanks" else f"群内提醒已确认（待回复 {len(missing)} 人）"
    if identity:
        detail += f"，发送身份 {identity}"
    return "success", detail, True


def stage(counts, number, title, operation):
    started = time.monotonic()
    log(f"阶段 {number}/2 · {title}")
    try:
        status, detail = operation()
    except (TaskError, OSError) as error:
        status = "failure"
        detail = str(error) if isinstance(error, TaskError) else "本地状态读取或写入失败"
    counts[status] += 1
    log(f"{ICONS[status]} {detail}（{time.monotonic() - started:.2f} 秒）")
    return status != "failure"


def compatibility_line(now, state, sent, dry_run):
    missing = [name for name in PEOPLE if name not in state["replied"]]
    print(f"{now:%Y-%m-%d %H:%M WIB} | replied: {state['replied'] or '-'} | "
          f"pending: {missing or '-'} | thanked: {state['thanked']} | "
          f"slot: {int(now.timestamp() // SLOT_SECONDS)} | sent: {sent} | dry_run: {dry_run}")


def dry_account(account, counts, now):
    simulated = dt.datetime.combine(now.date(), START, tzinfo=WIB)
    state = new_day(simulated, 0)
    api = OfflineTelegram(account)
    api.updates = [{"update_id": 0, "message": {
        "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
        "from": {"id": next(iter(account.participants))},
    }}]

    def poll():
        collect_replies(api, account, state, simulated, lambda value: None, False)
        if state["replied"] != [PEOPLE[0]] or state["offset"] != 1:
            raise TaskError("离线回复识别验证失败")
        return "success", "离线回复识别与游标更新通过"

    def send():
        def save(value):
            pass

        first, _, _ = send_attendance(api, account, state, simulated, True, False, save, False)
        repeated, _, _ = send_attendance(api, account, state, simulated, False, False, save, False)
        next_slot = simulated + dt.timedelta(seconds=SLOT_SECONDS)
        escalation, _, _ = send_attendance(api, account, state, next_slot, False, False, save, False)
        api.updates = [{"update_id": 1, "edited_message": {
            "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
            "from": {"id": next(reversed(account.participants))},
        }}]
        collect_replies(api, account, state, simulated, save, False)
        thanks, _, _ = send_attendance(api, account, state, next_slot, False, False, save, False)
        repeated_thanks, _, _ = send_attendance(api, account, state, next_slot, False, False, save, False)
        if (
            (first, repeated, escalation, thanks, repeated_thanks)
            != ("success", "alreadyComplete", "success", "success", "alreadyComplete")
            or len(api.sent) != 3 or "today, Nia?" not in api.sent[0]
            or "Still no reply from: Nia." not in api.sent[1] or not state["thanked"]
        ):
            raise TaskError("离线提醒、致谢或去重验证失败")
        return "success", "离线首轮提醒、后续提醒、致谢与去重验证通过"

    if stage(counts, 1, "模拟拉取群回复", poll):
        stage(counts, 2, "模拟处理提醒和致谢", send)
    else:
        stage(counts, 2, "模拟处理提醒和致谢", lambda: ("skipped", "回复阶段失败"))
    compatibility_line(now, new_day(now, 0), False, True)


def live_account(account, counts, now, force):
    with local_state(account) as (saved, save):
        first_run = saved is None or saved["date"] != now.date().isoformat()
        state = new_day(now, saved["offset"] if saved else 0) if first_run else saved
        api = Telegram(account.token)
        sent = False

        def poll():
            count = collect_replies(api, account, state, now, save, True)
            save(state)
            return "success", f"已核验 Telegram 更新 {count} 条，已确认回复 {len(state['replied'])} 人"

        def send():
            nonlocal sent
            if not force and dt.datetime.now(WIB).time() >= END:
                return "skipped", "已超过本日考勤时段"
            status, detail, sent = send_attendance(api, account, state, now, first_run, force, save, True)
            return status, detail

        if stage(counts, 1, "拉取群回复", poll):
            stage(counts, 2, "处理提醒和致谢", send)
        else:
            stage(counts, 2, "处理提醒和致谢", lambda: ("skipped", "回复阶段失败"))
        compatibility_line(now, state, sent, False)


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED
    script = Path(__file__).absolute()
    relative = next((script.relative_to(parent).as_posix() for parent in script.parents
                     if parent.name == "scripts"), "")
    return any(
        selector in (CATALOG_ID, "*")
        or "/" in selector and selector == relative
        or "/" not in selector and fnmatch.fnmatchcase(script.name, selector)
        for selector in re.split(r"[,;\s]+", selection) if selector
    )


PY_NOTIFY = """
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
path = sys.argv[2]
if path:
    spec = importlib.util.spec_from_file_location('notify', path)
    notify = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).parent))
    spec.loader.exec_module(notify)
else:
    if importlib.util.find_spec('notify') is None:
        sys.exit(75)
    import notify
if not callable(getattr(notify, 'send', None)):
    sys.exit(75)
sys.exit(1 if notify.send(*json.load(sys.stdin)) is False else 0)
"""

JS_NOTIFY = """
const fs = require('fs');
const notify = require(process.argv[1]);
if (typeof notify.sendNotify !== 'function') process.exit(75);
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve(notify.sendNotify(title, body)).then(result => {
  if (result === false) process.exitCode = 1;
}, () => { process.exitCode = 1; });
"""


def notify(summary, dry_run):
    if not notification_enabled():
        return "已关闭"
    body = (f"{summary['status']}｜账号总数 {summary['accounts']}，成功 {summary['succeeded']}，"
            f"失败 {summary['failed']}，跳过 {summary['skippedAccounts']}。")
    if dry_run:
        log(f"⏭️ 通知预演 · {body}")
        return "已预演"
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    directories = ([Path(custom).expanduser()] if custom else []) + [
        Path("/ql/data/scripts"), Path("/ql/scripts")
    ]
    payload = json.dumps([TITLE, body], ensure_ascii=False).encode()
    env = {key: value for key, value in os.environ.items() if key not in ACCOUNT_SECRETS}
    script_dir = str(Path(__file__).resolve().parent)
    commands = [[sys.executable, "-B", "-c", PY_NOTIFY, script_dir, ""]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-B", "-c", PY_NOTIFY, script_dir, str(path.resolve())])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JS_NOTIFY, str(path.resolve())])
    for command in commands:
        try:
            result = subprocess.run(command, input=payload, env=env, timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            continue
        except subprocess.TimeoutExpired:
            return "通知超时"
        if result.returncode != 75:
            return "调用完成" if result.returncode == 0 else "通知失败"
    return "未找到青龙通知组件"


def counters_line(counts):
    return (f"子任务 {sum(counts.values())}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failure']}")


def main():
    start = dt.datetime.now(WIB)
    clock = time.monotonic()
    dry_run = enabled("HADIRIN_DRY_RUN") or enabled("DRY_RUN")
    force = enabled("FORCE")
    scheduled_skip = not dry_run and not force and (start.weekday() >= 5 or not START <= start.time() < END)
    totals = Counter({key: 0 for key in ICONS})
    passed = failed = skipped = configuration_errors = 0
    print(f"========== {TITLE} ==========")
    log(f"开始时间 {start:%Y-%m-%d %H:%M:%S} WIB")
    configured_at = time.monotonic()
    log("阶段 0 · 读取账号配置")
    rows = account_rows()
    tokens = Counter(token for token, _ in rows if token)
    log(f"运行模式：{'离线预演' if dry_run else '强制实跑' if force else '定时实跑'}｜账号数 {len(rows)}")
    if not rows and not scheduled_skip:
        configuration_errors += 1
        log(f"❌ 配置错误：请设置 HADIRIN_ACCOUNTS（{time.monotonic() - configured_at:.2f} 秒）")
    else:
        log(f"✅ 账号配置读取完成（{time.monotonic() - configured_at:.2f} 秒）")
    if scheduled_skip:
        log("⏭️ 当前不在雅加达工作日考勤时段")

    for index, (token, fields) in enumerate(rows, start=1):
        account_started = time.monotonic()
        counts = Counter()
        log(f"账号 {index}/{len(rows)}")
        if scheduled_skip:
            stage(counts, 1, "拉取群回复", lambda: ("skipped", "当前不在考勤时段"))
            stage(counts, 2, "处理提醒和致谢", lambda: ("skipped", "本轮无需发送群消息"))
            compatibility_line(start, new_day(start, 0), False, False)
        else:
            try:
                account = parse_account(token, fields)
                if tokens[token] > 1:
                    raise TaskError("账号配置重复使用同一机器人令牌")
            except TaskError as error:
                configuration_errors += 1
                log(f"❌ 配置错误：{error}")
                stage(counts, 1, "拉取群回复", lambda: ("failure", "账号配置无效"))
                stage(counts, 2, "处理提醒和致谢", lambda: ("skipped", "账号配置无效"))
            else:
                try:
                    if dry_run:
                        dry_account(account, counts, start)
                    else:
                        live_account(account, counts, start, force)
                except (TaskError, OSError, ValueError) as error:
                    detail = str(error) if isinstance(error, TaskError) else "本地状态不可用"
                    stage(counts, 1, "准备考勤状态", lambda: ("failure", detail))
                    stage(counts, 2, "处理提醒和致谢", lambda: ("skipped", "无法准备本地状态"))
        totals.update(counts)
        if counts["failure"]:
            failed += 1
        elif counts["skipped"] == 2:
            skipped += 1
        else:
            passed += 1
        log(f"账号 {index} 统计｜{counters_line(counts)}｜耗时 {time.monotonic() - account_started:.2f} 秒")

    exit_code = 1 if failed or configuration_errors else 0
    if scheduled_skip:
        status = "skipped"
    elif configuration_errors and configuration_errors == max(len(rows), 1):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if passed else "failure"
    else:
        status = "dry-run" if dry_run else "success"
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(rows),
        "succeeded": passed, "failed": failed, "skippedAccounts": skipped,
        "configurationErrors": configuration_errors, "tasks": dict(totals), "exitCode": exit_code,
        "startedAt": start.isoformat(timespec="seconds"),
    }
    try:
        summary["notification"] = "无需通知" if scheduled_skip else notify(summary, dry_run)
    except Exception:
        summary["notification"] = "通知失败"
    finish = dt.datetime.now(WIB)
    summary["finishedAt"] = finish.isoformat(timespec="seconds")
    summary["durationSeconds"] = round(time.monotonic() - clock, 3)
    print("----------------------------------------")
    log(f"任务统计｜账号 {len(rows)}，成功 {passed}，失败 {failed}，跳过 {skipped}｜{counters_line(totals)}")
    log(f"结束时间 {finish:%Y-%m-%d %H:%M:%S} WIB｜总耗时 {summary['durationSeconds']:.2f} 秒｜通知 {summary['notification']}")
    labels = {"dry-run": "离线预演通过", "success": "实跑成功：已核验 Telegram 业务结果",
              "partial-failure": "部分账号失败", "failure": "任务失败",
              "configuration-error": "配置错误", "skipped": "时段外跳过"}
    log(f"最终状态：{labels[status]}")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
