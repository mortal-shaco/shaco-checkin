#!/usr/bin/env python3
# name: 蘑菇钉实习打卡
# cron: 1 18 * * *
# SPDX-License-Identifier: MIT
# Upstream: xczing/MoguCheckin (mogu-2.0.py, mogu.py)
# Date：2021.12.29
# Author：Edward
# Mail：edward.xyz@qq.com
# Blog：biubiubiu.ml
# Version：2.0
#
# Date：2022.01.01
# Author：Edward
# Mail：edward.xyz@qq.com
# Blog：biubiubiu.ml
# Version：3.0

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import builtins
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from fnmatch import fnmatchcase
import hashlib
import http.client
import importlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
import time


TASK_NAME = "蘑菇钉实习打卡"
CATALOG_ID = "2674135f3eeefd51"
CHINA_TZ = timezone(timedelta(hours=8))
HOST = "api.moguding.net"
SIGN_SUFFIX = "3478cbbc33f84bd00d75d7dfa69e0daa"
LOGIN_PATH = "/session/user/v1/login"
PLAN_PATH = "/practice/plan/v3/getPlanByStu"
CLOCK_PATH = "/attendence/clock/v2/save"
WEEKLY_PATH = "/practice/paper/v2/save"
ANDROID_UA = (
    "Mozilla/5.0 (Linux; U; Android 10; zh-cn; AQM-AL10 Build/HONORAQM-AL10) "
    "AppleWebKit/533.1 (KHTML, like Gecko) Version/5.0 Mobile Safari/533.1"
)
IOS_UA = "gxy/3.4.1 (iPhone; iOS 14.4; Scale/3.00)"
TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}
STAGES = ("登录", "查询实习计划", "实习打卡", "提交周报")
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
IDENTITY_FIELDS = (
    "nickname", "nickName", "username", "userName", "displayName", "publicUid", "publicUID",
)
PHONE_PATTERN = re.compile(r"(?<![0-9])(?:\+?86[ -]?)?1[3-9][0-9]{9}(?![0-9])")
CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")


class TaskError(Exception):
    """可直接写入日志的错误。"""


class RequestError(TaskError):
    """传输失败，服务端是否处理请求未知。"""


def now():
    return datetime.now(CHINA_TZ)


def log(message):
    print(f"[{now():%H:%M:%S}] {message}", flush=True)


def sign(*parts):
    return hashlib.md5(("".join(parts) + SIGN_SUFFIX).encode("utf-8")).hexdigest()


def request_api(path, payload, user_agent, token=None, signature=None):
    headers = {
        "Accept": "*/*",
        "Accept-Language": "en-CN;q=1, zh-Hans-CN;q=0.9",
        "Content-Type": "application/json;charset=UTF-8",
        "User-Agent": user_agent,
        "roleKey": "",
    }
    if token is not None:
        headers["Authorization"] = token
    if signature is not None:
        headers["sign"] = signature

    connection = http.client.HTTPSConnection(HOST, 9000, timeout=10)
    try:
        connection.request("POST", path, json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise TaskError(f"接口返回 HTTP {response.status}")
        body = response.read(1_048_577)
    except (OSError, http.client.HTTPException):
        raise RequestError("网络请求异常或超时") from None
    finally:
        connection.close()
    if len(body) > 1_048_576:
        raise TaskError("接口响应超过大小限制")
    try:
        result = json.loads(body)
    except (ValueError, RecursionError):
        raise TaskError("接口响应无法解析为 JSON") from None
    if not isinstance(result, dict) or type(result.get("code")) is not int:
        raise TaskError("接口响应缺少有效业务状态")
    if result["code"] != 200:
        raise TaskError("接口未确认业务成功")
    return result.get("data")


def read_api(path, payload, user_agent, token=None, signature=None):
    for attempt in range(1, 4):
        try:
            return request_api(path, payload, user_agent, token, signature)
        except RequestError:
            if attempt == 3:
                raise
            log(f"⚠️ 第 {attempt} 次请求传输失败，1 秒后重试")
            time.sleep(1)


def validate_coordinate(options, key, bound):
    value = options.get(key)
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise TaskError(f"请填写有效的 {key}")
    text = str(value).strip()
    try:
        number = Decimal(text)
        if not number.is_finite() or not -bound <= number <= bound:
            raise InvalidOperation
    except InvalidOperation:
        raise TaskError(f"请填写有效的 {key}") from None
    return text


def required_text(options, key):
    value = options.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TaskError(f"请填写 {key}")
    return value.strip()


def parse_account(line, options, tasks, today):
    phone, delimiter, password = line.partition("|")
    phone = phone.strip()
    if not delimiter or not phone or not password.strip():
        raise TaskError("账号格式应为 手机号|密码")
    if not isinstance(options, dict):
        raise TaskError("该账号的 MOGU_OPTIONS 配置应为 JSON 对象")

    device = options.get("device", "Android")
    if device not in ("Android", "iOS"):
        raise TaskError("device 应为 Android 或 iOS")
    login_type = options.get("loginType", options.get("ltype", device.lower()))
    clock_type = options.get("clockType", options.get("stype", "END"))
    if login_type not in ("android", "ios"):
        raise TaskError("loginType 应为 android 或 ios")
    if clock_type not in ("START", "END"):
        raise TaskError("clockType 应为 START 或 END")

    default_agent = IOS_UA if device == "iOS" else ANDROID_UA
    user_agent = options.get("userAgent", options.get("ua", options.get("UA", default_agent)))
    if (
        not isinstance(user_agent, str)
        or not user_agent.strip()
        or CONTROL_PATTERN.search(user_agent)
        or not user_agent.isascii()
    ):
        raise TaskError("userAgent 应为非空单行 ASCII 文本")

    clock_data = {}
    if "clock" in tasks:
        clock_data = {
            "device": device,
            "type": clock_type,
            "country": "中国",
            "state": "NORMAL",
            "attendanceType": "",
            "province": required_text(options, "province"),
            "city": required_text(options, "city"),
            "address": required_text(options, "address"),
            "longitude": validate_coordinate(options, "longitude", 180),
            "latitude": validate_coordinate(options, "latitude", 90),
        }
    weekly_data = {}
    if "weekly" in tasks:
        raw_date = required_text(options, "startDate")
        try:
            if not re.fullmatch(r"[0-9]{8}", raw_date):
                raise ValueError
            internship_start = datetime.strptime(raw_date, "%Y%m%d").date()
        except ValueError:
            raise TaskError("startDate 应为有效的 YYYYMMDD 日期") from None
        if internship_start > today:
            raise TaskError("startDate 不得晚于当天")
        content = required_text(options, "weeklyContent")
        if today.weekday() == 6:
            monday = today - timedelta(days=6)
            first_monday = internship_start - timedelta(days=internship_start.weekday())
            week = (monday - first_monday).days // 7 + 1
            weekly_data = {
                "weeks": f"第{week}周",
                "title": f"第{week}周总结",
                "reportType": "week",
                "urlIsIslegal": False,
                "startTime": f"{monday} 00:00:00",
                "endTime": f"{today} 23:59:59",
                "content": content,
            }

    login_data = {"phone": phone, "password": password, "loginType": login_type}
    return login_data, user_agent, clock_data, weekly_data


def get_identity(data, credentials, token):
    profiles = [data]
    for key in ("user", "userInfo", "profile"):
        if isinstance(data.get(key), dict):
            profiles.append(data[key])

    private_values = [credentials["phone"], credentials["password"], token]
    for profile in profiles:
        for key in (
            "phone", "mobile", "deviceId", "imei", "imsi", "sessionId", "session", "cookie",
            "token", "accessToken", "refreshToken", "authorization", "sign",
        ):
            if isinstance(profile.get(key), str) and profile[key]:
                private_values.append(profile[key])
    for field in IDENTITY_FIELDS:
        for profile in profiles:
            value = profile.get(field)
            if field in ("publicUid", "publicUID") and type(value) is int:
                value = str(value)
            if (
                isinstance(value, str) and value.strip()
                and not CONTROL_PATTERN.search(value) and not PHONE_PATTERN.search(value)
                and not any(value == private or (len(private) >= 4 and private in value)
                            for private in private_values)
            ):
                return value
    return None


def login(credentials, user_agent):
    data = read_api(LOGIN_PATH, credentials, user_agent)
    if not isinstance(data, dict):
        raise TaskError("登录响应缺少账号数据")
    token = data.get("token")
    user_id = data.get("userId")
    if not all(isinstance(value, str) and value.strip() for value in (token, user_id)):
        raise TaskError("登录响应缺少有效会话或账号标识")
    if CONTROL_PATTERN.search(token) or not token.isascii():
        raise TaskError("登录响应中的会话格式无效")
    return token, user_id, get_identity(data, credentials, token)


def get_plan(user_agent, token, user_id):
    plans = read_api(PLAN_PATH, {"paramsType": "student"}, user_agent, token, sign(user_id, "student"))
    plan_id = plans[0].get("planId") if isinstance(plans, list) and plans and isinstance(plans[0], dict) else None
    if not isinstance(plan_id, str) or not plan_id.strip():
        raise TaskError("接口未返回有效的首个实习计划")
    return plan_id


def submit(path, payload, user_agent, token, signature):
    try:
        request_api(path, payload, user_agent, token, signature)
    except TaskError as error:
        raise TaskError(f"{error}，提交未经确认，请在客户端核对") from None
    return True


def step(index, counts, action=None, skipped="", success=""):
    start = time.monotonic()
    log(f"阶段 {index}/{len(STAGES)} · {STAGES[index - 1]}")
    status = "skipped"
    result = None
    detail = skipped
    if action is not None:
        try:
            result = action()
            status, detail = "success", success
        except TaskError as error:
            status, detail = "failure", str(error)
        except Exception:
            status, detail = "failure", "阶段执行异常"
    counts[status] += 1
    log(f"{ICONS[status]} {detail} · 耗时 {time.monotonic() - start:.2f} 秒")
    return result


def no_steps(counts, reason):
    for index in range(1, len(STAGES) + 1):
        step(index, counts, skipped=reason)


def run_account(line, options, tasks, today, dry_run, counts):
    try:
        credentials, user_agent, clock_data, weekly_data = parse_account(line, options, tasks, today)
    except TaskError as error:
        log(f"❌ 配置校验失败 · {error}")
        no_steps(counts, "该账号配置无效")
        return False, False

    weekly_skip = "北京时间非周日" if "weekly" in tasks else "未启用周报"
    if dry_run or not (clock_data or weekly_data):
        reason = "离线预演，未发送请求" if dry_run else "本日无到期任务"
        step(1, counts, skipped=reason)
        step(2, counts, skipped=reason)
        step(3, counts, skipped=reason if clock_data else "未启用打卡")
        step(4, counts, skipped=reason if weekly_data else weekly_skip)
        return True, False

    login_result = step(1, counts, lambda: login(credentials, user_agent), success="登录成功")
    plan_id = None
    if login_result:
        token, user_id, identity = login_result
        if identity:
            log(f"账号身份 · {identity}")
        plan_id = step(2, counts, lambda: get_plan(user_agent, token, user_id), success="实习计划查询成功")
    else:
        step(2, counts, skipped="登录未成功")

    clock_success = False
    if clock_data and plan_id:
        clock_data["planId"] = plan_id
        direction = "上班" if clock_data["type"] == "START" else "下班"
        clock_success = step(
            3, counts,
            lambda: submit(
                CLOCK_PATH, clock_data, user_agent, token,
                sign(clock_data["device"], clock_data["type"], plan_id, user_id, clock_data["address"]),
            ),
            success=f"{direction}打卡成功!",
        )
    else:
        step(3, counts, skipped="实习计划未取得" if clock_data else "未启用打卡")

    weekly_success = False
    if weekly_data and plan_id and (not clock_data or clock_success):
        weekly_data["planId"] = plan_id
        weekly_success = step(
            4, counts,
            lambda: submit(
                WEEKLY_PATH, weekly_data, user_agent, token,
                sign(user_id, "week", plan_id, weekly_data["title"]),
            ),
            success="提交周报成功！",
        )
    else:
        reason = "实习计划未取得" if not plan_id else "打卡未成功"
        step(4, counts, skipped=reason if weekly_data else weekly_skip)
    return counts["failure"] == 0, bool(clock_success or weekly_success)


def task_options(account_count):
    raw_tasks = os.environ.get("MOGU_TASKS", "clock")
    tasks = {task.strip().lower() for task in raw_tasks.split(",")}
    if not tasks or tasks - {"clock", "weekly"}:
        raise TaskError("MOGU_TASKS 应为 clock、weekly 或 clock,weekly")
    try:
        options = json.loads(os.environ.get("MOGU_OPTIONS", "{}"))
    except (ValueError, RecursionError):
        raise TaskError("MOGU_OPTIONS 不是有效的 JSON") from None
    if isinstance(options, dict):
        options = [options] * account_count
    if not isinstance(options, list) or len(options) != account_count:
        raise TaskError("MOGU_OPTIONS 应为对象或按账号顺序排列且等长的数组")
    return tasks, options


def notification_selected():
    switch = os.environ.get("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch not in TRUE_VALUES | {"auto"}:
        return False
    selection = os.environ.get("QINGLONG_NOTIFY_SCRIPTS", "")
    selectors = re.split(r"[,;\s]+", selection.strip().replace("\\", "/"))
    path = Path(__file__).resolve()
    relative_paths = set()
    for root in (Path.cwd(), Path("/ql/data/scripts"), Path("/ql/scripts")):
        try:
            relative_paths.add(path.relative_to(root).as_posix())
        except ValueError:
            pass
    for index, part in enumerate(path.parts[:-1]):
        if part == "scripts":
            relative_paths.add("/".join(path.parts[index + 1:]))
    return any(
        selector in relative_paths or selector == CATALOG_ID or fnmatchcase(path.name, selector)
        for selector in selectors if selector
    )


def find_notifier():
    api = globals().get("QLAPI", getattr(builtins, "QLAPI", None))
    sender = getattr(api, "systemNotify", None)
    if callable(sender):
        return sender
    try:
        sender = getattr(importlib.import_module("notify"), "send", None)
        if callable(sender):
            return sender
    except (Exception, SystemExit):
        pass

    paths = [Path("/ql/data/scripts/notify.py"), Path("/ql/scripts/notify.py")]
    configured_dir = os.environ.get("QINGLONG_NOTIFY_DIR")
    if configured_dir:
        paths.insert(0, Path(configured_dir) / "notify.py")
    for path in paths:
        try:
            if not path.is_file():
                continue
            spec = importlib.util.spec_from_file_location("_mogu_qinglong_notify", path)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if callable(getattr(module, "send", None)):
                return module.send
        except (Exception, SystemExit):
            continue
    return None


def notify(dry_run, status_label, account_count, successes, failures):
    if not notification_selected():
        return "未启用"
    if dry_run:
        return "离线预演，未发送"
    body = f"{status_label}\n账号总数 {account_count}，成功 {successes}，失败 {failures}。"
    try:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sender = find_notifier()
            if sender is None:
                return "通知组件不可用"
            if sender(TASK_NAME, body) is False:
                return "通知发送失败"
    except (Exception, SystemExit):
        return "通知发送失败"
    return "已交给青龙通知"


def new_counts():
    return dict.fromkeys(ICONS, 0)


def describe_steps(counts):
    return (
        f"总任务 {sum(counts.values())} · 成功 {counts['success']} · "
        f"已完成 {counts['alreadyComplete']} · 跳过 {counts['skipped']} · 失败 {counts['failure']}"
    )


def main():
    started = now()
    start = time.monotonic()
    dry_value = os.environ.get("MOGU_DRY_RUN", "0").strip().lower()
    dry_run = dry_value in TRUE_VALUES
    invalid_dry_run = not dry_run and dry_value not in FALSE_VALUES
    lines = [line for line in os.environ.get("MOGU_ACCOUNTS", "").split("\n") if line.strip()]
    authenticated_mutations = False
    successes = failures = 0
    steps = new_counts()
    log(f"========== {TASK_NAME} ==========")
    log(f"开始时间 · {started:%Y-%m-%d %H:%M:%S}（北京时间）")
    log(f"运行模式 · {'离线预演' if dry_run else '实况'} · 账号数 {len(lines)}")
    try:
        if invalid_dry_run:
            raise TaskError("MOGU_DRY_RUN 应为有效的开关值")
        if not lines:
            raise TaskError("请在 MOGU_ACCOUNTS 中配置至少一个账号")
        tasks, options = task_options(len(lines))
    except TaskError as error:
        log(f"❌ 配置错误 · {error}")
        status, label, exit_code = "configuration-error", "配置错误", 1
        failures = len(lines)
    else:
        today = started.date()
        for index, (line, entry) in enumerate(zip(lines, options), 1):
            counts = new_counts()
            account_start = time.monotonic()
            log(f"---------- 账号 {index}/{len(lines)} ----------")
            if line.endswith("\r"):
                line = line[:-1]
            ok, mutated = run_account(line, entry, tasks, today, dry_run, counts)
            authenticated_mutations = authenticated_mutations or mutated
            successes += int(ok)
            failures += int(not ok)
            for key, count in counts.items():
                steps[key] += count
            log(f"{'✅' if ok else '❌'} 账号 {index} · {describe_steps(counts)} · 耗时 {time.monotonic() - account_start:.2f} 秒")

        if failures:
            status, label, exit_code = ("partial-failure", "部分账号失败", 1) if successes else ("failure", "任务失败", 1)
        elif dry_run:
            status, label, exit_code = "dry-run", "离线预演通过", 0
        elif authenticated_mutations:
            status, label, exit_code = "success", "业务执行成功", 0
        else:
            status, label, exit_code = "success", "本日无到期任务", 0

    try:
        notification = notify(dry_run or invalid_dry_run, label, len(lines), successes, failures)
    except (Exception, SystemExit):
        notification = "通知处理异常"
    elapsed = round(time.monotonic() - start, 2)
    log("========================================")
    log(f"账号统计 · 总数 {len(lines)} · 成功 {successes} · 失败 {failures}")
    log(f"子任务统计 · {describe_steps(steps)}")
    log(f"任务总耗时 · {elapsed:.2f} 秒 · 通知状态 · {notification}")
    log(f"完成时间 · {now():%Y-%m-%d %H:%M:%S}（北京时间）")
    log(f"最终状态 · {label}")
    print("TASK_SUMMARY=" + json.dumps({
        "status": status,
        "mode": "dry-run" if dry_run else "live",
        "accounts": {"total": len(lines), "success": successes, "failure": failures},
        "steps": {"total": sum(steps.values()), **steps},
        "durationSeconds": elapsed,
        "notification": notification,
        "exitCode": exit_code,
    }, ensure_ascii=False, separators=(",", ":")), flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
