#!/usr/bin/env python3
# name: M-SEC 每日签到与积分查询
# cron: 6,44 8,9 * * *
# SPDX-License-Identifier: MIT
# Sources: crazy0x70/EZ-Checkin and pip-in-head/EZ-Chicken-OCR.
# Copyright (c) 2025 菜鸟
# Copyright (c) 2025 crazy0x70
# Copyright (c) 2025 dakeguo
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
"""本人官网会话的 M-SEC 签到、只读核验和积分查询。"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from datetime import date, datetime, timedelta
import fnmatch
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo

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

TITLE = "M-SEC 每日签到与积分查询"
CATALOG = "8381000e0a1ea0a9"
BASE = "https://msec.nsfocus.com"
DEFAULT_TZ = ZoneInfo("Asia/Shanghai")
TRUE = {"1", "true", "yes", "on"}
FALSE = {"", "0", "false", "no", "off"}
COUNTS = ("success", "alreadyComplete", "skipped", "failed")
ICON = {"success":"✅", "alreadyComplete":"☑️", "skipped":"⏭️", "failed":"❌"}
WEBHOOK_KEYS = ("LARK_WEBHOOK", "FEISHU_WEBHOOK")
WEBHOOK_HOSTS = {"LARK_WEBHOOK":"open.larksuite.com", "FEISHU_WEBHOOK":"open.feishu.cn"}
SLOTS = {(8,6):"msec", (9,44):"ez"}

def notice_selected(env):
    mode = env.get("QINGLONG_NOTIFY", "").strip().lower()
    if mode in TRUE:
        return True
    if mode in FALSE - {""} or mode not in {"", "auto"}:
        return False
    identities = (CATALOG, TITLE, "ez", "ez.py", "scripts/ez.py", "f37fb5e9e5ff6414", "task_f37fb5e9.py", "scripts/task_f37fb5e9.py")
    return any(fnmatch.fnmatchcase(item.casefold(), pattern.casefold())
               for pattern in re.split(r"[,;\s]+", env.get("QINGLONG_NOTIFY_SCRIPTS", "")) if pattern
               for item in identities)


def deliver(command, payload, env):
    try:
        result = subprocess.run(command, env=env, input=payload, text=True, timeout=20,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def notice(env, body, offline):
    if not notice_selected(env):
        return "disabled"
    if offline:
        return "dry-run"
    folders = [Path("/ql/data/scripts"), Path("/ql/scripts")]
    if directory := env.get("QINGLONG_NOTIFY_DIR", "").strip():
        folders.insert(0, Path(directory).resolve())
    child_env = {key:value for key,value in env.items() if not key.upper().startswith(("MSEC_", "EZ_")) and key.upper() not in {*WEBHOOK_KEYS,"CAPTCHA_TOKEN"}}
    payload = json.dumps({"title":TITLE,"body":body}, ensure_ascii=False)
    runner = """
import importlib.util
import json
import sys
sys.path.insert(0, sys.argv[2])
if sys.argv[1]:
    spec=importlib.util.spec_from_file_location('qinglong_notify', sys.argv[1])
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
else:
    import notify as module
data=json.load(sys.stdin)
if module.send(data['title'],data['body']) is False:
    sys.exit(1)
"""
    hooks = dict.fromkeys(["", *(str(folder/"notify.py") for folder in folders if (folder/"notify.py").is_file())])
    for hook in hooks:
        if deliver([sys.executable,"-c",runner,hook,str(Path(__file__).resolve().parent)],payload,child_env):
            return "sent"
    node=shutil.which("node",path=env.get("PATH"))
    if node:
        sender=("const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
                "Promise.resolve(require(process.argv[1]).sendNotify(a.title,a.body))"
                ".then(ok=>{if(ok===false)process.exitCode=1}).catch(()=>process.exitCode=1);")
        for hook in dict.fromkeys(folder/"sendNotify.js" for folder in folders):
            if hook.is_file() and deliver([node,"-e",sender,str(hook)],payload,child_env):
                return "sent"
    return "unavailable"



class SafeError(Exception):
    """One sanitized configuration or business problem."""


class ServiceStop(SafeError):
    """Authentication or traffic controls require the whole run to stop."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ServiceStop("M-SEC 要求重新登录，已停止本次访问")


class Arguments(argparse.ArgumentParser):
    def error(self, _message):
        raise SafeError("命令行参数无效，请使用 --help 查看")


def log(message):
    print(f"[{datetime.now(DEFAULT_TZ):%H:%M:%S}] {message}", flush=True)


def flag(env, key, default="0"):
    value = env.get(key, default).strip().lower()
    if value in TRUE:
        return True
    if value in FALSE:
        return False
    raise SafeError(f"{key} 必须为布尔值")


def stage(stats, name, operation):
    started = time.monotonic()
    state, detail = "failed", "操作未确认"
    log(f"⏳ 阶段 {name}开始")
    try:
        state, detail, result = operation()
        return result
    except SafeError as error:
        detail = str(error)
        raise
    except OSError:
        detail = "本地文件操作失败，详情已隐藏"
        raise SafeError(detail) from None
    finally:
        stats[state] += 1
        log(f"{ICON[state]} 阶段 {name}；{detail}；耗时 {time.monotonic()-started:.2f} 秒")


def limited_response(url, body, token="", timeout=20):
    headers={"Accept":"application/json","Content-Type":"application/json"}
    if token:
        headers["Authorization"]=token
        headers["Origin"]=BASE
        headers["Referer"]=BASE+"/"
    req=Request(url,data=json.dumps(body,separators=(",",":")).encode("utf-8"),headers=headers,method="POST")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=timeout) as response:
            raw=response.read(65_537)
            status=response.status
    except HTTPError as error:
        status=error.code
        raw=error.read(65_537) if error.fp is not None else b""
        if error.fp is not None:
            error.close()
    except (URLError,OSError):
        raise SafeError("服务网络错误或会话暂不可用") from None
    if status in {401,403,412,418,429,503}:
        raise ServiceStop(f"服务 HTTP {status}，请在官方网页核对会话或稍后办理")
    if len(raw)>65_536:
        raise SafeError("服务响应超过限制")
    if raw.lstrip().startswith(b"<"):
        raise ServiceStop("服务返回验证或登录网页")
    try:
        value=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        raise SafeError("服务响应不是有效 JSON") from None
    if not isinstance(value,dict):
        raise SafeError("服务回执结构不符")
    return status,value


def call(route, body, token, timeout):
    status, reply=limited_response(BASE+"/backend_api"+route,body,token,timeout)
    data=reply.get("data")
    messages=[reply.get(key) for key in ("message","msg","tip","errorMsg")]
    if isinstance(data,str):
        messages.append(data)
    code=reply.get("status")
    if str(code) in {"401","403","412","418","429","503"} or any(
        isinstance(msg,str) and re.search(r"captcha|验证码|安全验证|人机验证|重新登录|登录失效|请求频繁|限流|风控",msg,re.I)
        for msg in messages
    ):
        raise ServiceStop("M-SEC 要求重新登录、完成验证或限制访问")
    return status,code,data,messages


def history(token, day, timeout):
    body={"start_date":day.isoformat(),"days":1}
    status,code,data,_=call("/checkin/history",body,token,timeout)
    records=data.get("records_list") if isinstance(data,dict) else None
    rows=records.get("list") if isinstance(records,dict) else None
    if status!=200 or code!=200 or not isinstance(rows,list):
        raise SafeError("签到历史回执无法确认，已跳过签到提交")
    try:
        dates=[date.fromisoformat(row["date"]) for row in rows]
    except (KeyError,TypeError,ValueError):
        raise SafeError("签到历史缺少有效日期") from None
    return day in dates


def submit_once(token, day, timeout):
    status,code,_data,messages=call("/checkin/checkin",{},token,timeout)
    if status in {200,400} and code==400 and any(isinstance(value,str) and "已经签到" in value for value in messages):
        return "alreadyComplete","服务明确返回已完成签到","alreadyComplete"
    if status!=200 or code!=200:
        raise SafeError("签到提交回执没有确认成功")
    if not history(token,day,timeout):
        raise SafeError("签到写入后历史未确认；本轮已结束提交")
    return "success","一次签到已由只读历史核验","success"


def points(token,timeout):
    status,code,data,_=call("/point/common/get",{},token,timeout)
    if status!=200 or code!=200 or not isinstance(data,dict):
        raise SafeError("积分回执没有确认成功")
    total,accrued=data.get("total"),data.get("accrued")
    if any(type(value) not in (int,float) or value<0 or (isinstance(value,float) and not math.isfinite(value))
           for value in (total,accrued)):
        raise SafeError("服务未返回有效当前与累计积分")
    return total,accrued


def parse_ez(accounts_raw,config_path):
    if accounts_raw.strip():
        rows=[]
        for line in accounts_raw.splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except (ValueError,RecursionError):
                rows.append(None)
        return rows,{}
    if not config_path.is_file():
        return [],{}
    try:
        with config_path.open("rb") as file:
            raw=file.read(1_048_577)
        if len(raw)>1_048_576:
            raise ValueError
        text=raw.decode()
        try:
            data=json.loads(text)
        except ValueError:
            data=dict(line.split("=",1) for line in text.splitlines()
                      if "=" in line and not line.lstrip().startswith("#"))
            data={key.strip():value.strip() for key,value in data.items()}
        if not isinstance(data,dict):
            raise ValueError
    except (OSError,ValueError,UnicodeError,RecursionError):
        raise SafeError("旧 JSON 配置无法读取") from None
    rows=[value for key,value in data.items() if key.startswith("user") and isinstance(value,dict)]
    if not rows and (data.get("Authorization") or data.get("authorization")):
        rows=[data]
    return rows,{key:data.get(key,"") for key in WEBHOOK_KEYS}


def parse_msec(raw):
    for row in raw.splitlines():
        item=row.strip()
        if not item or item.startswith("#"):
            continue
        if "|" not in item:
            yield {"Authorization":item}
        else:
            fields=item.split("|",2)
            yield {"username":fields[0],"Authorization":fields[2] if len(fields)==3 else ""}


def account_key(token, username):
    token_key=re.sub(r"^Bearer\s+","",token,flags=re.I).strip()
    return {key for key in (("session",token_key),("username",username)) if key[1]}


def accounts(env,profile,args):
    default_hooks={}
    ez_rows,msec_rows=[],[]
    if profile in {"ez","all"}:
        ez_rows,default_hooks=parse_ez(env.get("EZ_ACCOUNTS",""),Path(args.config_file).expanduser())
    if profile in {"msec","all"}:
        msec_rows=list(parse_msec(env.get("MSEC_ACCOUNTS","")))
    items=[]
    for label,collection in (("ez",ez_rows),("msec",msec_rows)):
        for row in collection:
            if not isinstance(row,dict):
                items.append(None)
                continue
            token=row.get("Authorization") or row.get("authorization") or ""
            user=row.get("username") or ""
            if any(not isinstance(value,str) or any(ord(ch)<32 or ord(ch)>126 for ch in value)
                   for value in (token,)) or not isinstance(user,str) or any(ord(ch)<32 or ord(ch)==127 for ch in user):
                items.append(None)
                continue
            hooks={}
            if label=="ez":
                hooks={key:override or row.get(key) or default_hooks.get(key) or env.get(key,"")
                       for key,override in zip(WEBHOOK_KEYS,(args.lark,args.feishu))}
            items.append({"source":label,"token":token.strip(),"user":user.strip(),"hooks":hooks})
    return items


def state_record(state_path,record_key,total,accrued,when):
    import fcntl
    lock=state_path.with_name("."+state_path.name+".lock")
    handle=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(handle,"rb") as lock_file:
        fcntl.flock(lock_file.fileno(),fcntl.LOCK_EX)
        if state_path.is_symlink():
            raise SafeError("本地积分记录是符号链接")
        try:
            state=json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        except (OSError,ValueError,UnicodeError,RecursionError):
            raise SafeError("旧积分记录无法读取，已保留原文件") from None
        if not isinstance(state,dict):
            raise SafeError("旧积分记录结构错误，已保留原文件")
        # Existing file keys intentionally retain the original EZ field-value mapping.
        state[record_key]={"current_points":accrued,"total_points":total,"last_update":when.isoformat()}
        temp=None
        try:
            with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=state_path.parent,delete=False) as stream:
                temp=Path(stream.name)
                json.dump(state,stream,ensure_ascii=False,indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp,state_path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)


def webhook_target(value,brand):
    host=WEBHOOK_HOSTS[brand]
    prefix=f"https://{host}/open-apis/bot/v2/hook/"
    if not isinstance(value,str):
        raise SafeError("机器人目标格式无效")
    short=value.removeprefix(prefix)
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,200}",short):
        raise SafeError("机器人目标仅接受官方同类 Webhook")
    return prefix+short


def notify_bots(grouped, footer, timeout):
    for (brand,value), summaries in grouped.items():
        try:
            link=webhook_target(value,brand)
            summary="\n".join([TITLE,*summaries,footer])
            status,reply=limited_response(link,{"msg_type":"text","content":{"text":summary}},timeout=timeout)
            ok=status==200 and reply.get("code",reply.get("StatusCode"))==0
            log(f"📨 {brand} 通知{'已发送' if ok else '未确认成功'}")
        except ServiceStop:
            log("⏭️ 机器人服务要求验证或限流，已停止后续机器人通知")
            return
        except SafeError:
            log("⚠️ 机器人通知失败，保留业务结果")


def main(argv=None,env=None):
    env=os.environ if env is None else env
    began=time.monotonic()
    started=datetime.now(DEFAULT_TZ)
    dry=any(env.get(key,"").strip().lower() in TRUE for key in ("EZ_DRY_RUN","MSEC_DRY_RUN"))
    rows,results,notices=[],[],{}
    profile="scheduled"
    error=""
    stopped=False
    skipped_window=False
    try:
        parser=Arguments(description=__doc__)
        parser.add_argument("--mode",choices=("scheduled","all","ez","msec"),default="scheduled")
        parser.add_argument("--config-file",default="config.json")
        parser.add_argument("--lark",default="")
        parser.add_argument("--feishu",default="")
        parser.add_argument("--tz",default=env.get("TZ","Asia/Shanghai"))
        parser.add_argument("--daemon",action="store_true")
        args,extra=parser.parse_known_args(argv)
        for value in extra:
            if value.startswith("lark="):
                args.lark=args.lark or value.split("=",1)[1]
            elif value.startswith("feishu="):
                args.feishu=args.feishu or value.split("=",1)[1]
            else:
                raise SafeError("命令行参数无效")
        tz=ZoneInfo(args.tz)
        started=datetime.now(tz)
        configured_dry={"ez":flag(env,"EZ_DRY_RUN"),"msec":flag(env,"MSEC_DRY_RUN")}
        profile=args.mode
        if args.daemon and profile not in {"scheduled","ez"}:
            raise SafeError("旧 --daemon 模式仅适用于原 EZ 配置")
        if profile=="scheduled":
            if args.daemon:
                profile="ez"
            else:
                profile=SLOTS.get((started.hour,started.minute),"all" if dry else "")
        if profile:
            dry=any(configured_dry[key] for key in (("ez","msec") if profile=="all" else (profile,)))
        timeout=float(env.get("MSEC_TIMEOUT","20"))
        if not 5<=timeout<=60:
            raise SafeError("MSEC_TIMEOUT 应在 5 至 60 秒之间")
        use_state=flag(env,"EZ_SAVE_STATE")
        if profile:
            rows=accounts(env,profile,args)
            if not rows:
                raise SafeError("未配置所选模式的本人会话")
        else:
            skipped_window=True
    except (ValueError,KeyError,OSError,SafeError) as problem:
        timeout=20
        error=str(problem) if isinstance(problem,SafeError) else "配置或时区不符合要求"

    log(f"🚀 {TITLE}；开始时间 {started.isoformat(timespec='seconds')}；模式 {profile or '无定时任务'}；"
        f"{'断网预演' if dry else '本人官网会话'}；账号 {len(rows)}")
    if any(env.get(key) for key in ("EZ_PASSWORD_LOGIN","EZ_SAVE_TOKEN","CAPTCHA_TOKEN")):
        log("⏭️ 旧密码、验证及自动令牌写回配置请改为在官网登录后提供本人会话")
    if error:
        log("❌ "+error)
    seen=set()
    for index,entry in enumerate(rows,1):
        at=time.monotonic()
        stats=dict.fromkeys(COUNTS,0)
        record={"account":index,"status":"failed","tasks":stats}
        results.append(record)
        prefix=f"账号 {index}"
        log(f"👤 {prefix}；脱敏会话序号")
        if stopped:
            stats["skipped"]+=1
            record["status"]="skipped"
            log(f"⏭️ {prefix}；服务限制后未启动")
            continue
        keys=account_key(entry["token"],entry["user"]) if entry else set()
        try:
            if entry is None:
                raise SafeError("旧账号配置格式错误")
            token=entry["token"]
            if token and not keys.isdisjoint(seen):
                stats["skipped"]+=1
                record["status"]="duplicate"
                log(f"⏭️ {prefix}；同一本人会话或显式账号已处理")
                continue
            if not token:
                raise SafeError("请在 M-SEC 官网正常登录后更新本人 Authorization")
            seen.update(keys)
            stage(stats,f"{prefix} 本地配置",lambda:("success","本人会话格式通过",None))
            if dry:
                stats["skipped"]+=3
                record["status"]="dry-run"
                log(f"⏭️ {prefix}；断网预演通过，未访问历史、签到、积分")
                continue
            today=started.astimezone(DEFAULT_TZ).date()
            is_signed=stage(stats,f"{prefix} 签到历史",
                            lambda:("success","官方当天历史已核对",history(token,today,timeout)))
            if is_signed:
                sign_state=stage(stats,f"{prefix} 每日签到",lambda:("alreadyComplete","今日已签到","alreadyComplete"))
            else:
                sign_state=stage(stats,f"{prefix} 每日签到",lambda:submit_once(token,today,timeout))
            total,accrued=stage(stats,f"{prefix} 积分查询",
                                lambda:("success","当前与累计积分已核验",points(token,timeout)))
            log(f"💰 {prefix} 当前积分 {total}；累计积分 {accrued}")
            if use_state and entry["source"]=="ez":
                def save_points():
                    state_record(Path(env.get("EZ_STATE_FILE","points_state.json")),entry["user"] or f"账号{index}",total,accrued,started)
                    return "success","原积分历史字段已更新",None
                stage(stats,f"{prefix} 本地积分记录",save_points)
            record.update(status=sign_state,points=total,accrued=accrued)
            for key,value in entry["hooks"].items():
                if isinstance(value,str) and value:
                    notices.setdefault((key,value),[]).append(f"{prefix} 当前积分 {total}；累计积分 {accrued}")
        except ServiceStop as problem:
            stopped=True
            if not stats["failed"]:
                stats["failed"]+=1
            log(f"❌ {prefix}；{problem}")
        except SafeError as problem:
            if not stats["failed"]:
                stats["failed"]+=1
            log(f"❌ {prefix}；{problem}")
        finally:
            record["durationSeconds"]=round(time.monotonic()-at,3)
            log(f"📋 {prefix}；任务 {sum(stats.values())}；成功 {stats['success']}；已完成 {stats['alreadyComplete']}；"
                f"跳过 {stats['skipped']}；失败 {stats['failed']}；耗时 {record['durationSeconds']:.3f} 秒")
    per={status:sum(row["status"]==status for row in results) for status in
         ("success","alreadyComplete","failed","duplicate","skipped","dry-run")}
    stats={key:sum(row["tasks"][key] for row in results) for key in COUNTS}
    code=int(bool(error or per["failed"]))
    status=("configuration-error" if error else "service-stopped" if stopped else
            ("partial-failure" if per["success"] or per["alreadyComplete"] else "failure") if code else
            "dry-run" if dry else "skipped" if skipped_window else "success")
    lines=[
        f"任务 {sum(stats.values())}；成功 {stats['success']}；已完成 {stats['alreadyComplete']}；跳过 {stats['skipped']}；失败 {stats['failed']}",
        f"账号 {len(rows)}；成功 {per['success']}；已完成 {per['alreadyComplete']}；"
        f"跳过 {per['skipped']+per['duplicate']}；失败 {per['failed']}；预演 {per['dry-run']}",
        f"最终状态 {status}",
    ]
    footer,_=random_text(dry_run=dry or stopped or bool(error) or skipped_window,timeout=3)
    begin_notice=time.monotonic()
    log("⏳ 通知汇总开始")
    notification=notice(env,"\n".join([*lines,footer]),dry) if not skipped_window else "skipped"
    if not (dry or stopped or error):
        notify_bots(notices,footer,timeout)
    log(f"📨 通知 {notification}；耗时 {time.monotonic()-begin_notice:.2f} 秒")
    for detail in lines[:2]:
        log("📊 "+detail)
    ended=datetime.now(DEFAULT_TZ)
    elapsed=round(time.monotonic()-began,3)
    log(f"🏁 完成时间 {ended.isoformat(timespec='seconds')}；总耗时 {elapsed:.3f} 秒；状态 {status}")
    print("TASK_SUMMARY="+json.dumps({"status":status,"mode":profile,"accounts":len(rows),"accountStatistics":per,
        "tasks":stats,"results":results,"exitCode":code,"startedAt":started.isoformat(),"finishedAt":ended.isoformat(),
        "durationSeconds":elapsed,"notification":notification},ensure_ascii=False,separators=(",",":")),flush=True)
    print(footer,flush=True)
    if error or dry or stopped or skipped_window or not args.daemon:
        return code
    # Use the original explicitly selected long-running EZ mode only with the legacy daemon argument.
    try:
        options=list(argv if argv is not None else sys.argv[1:])
        options=[value for value in options if value!="--daemon"]
        if "--mode" not in options and not any(value.startswith("--mode=") for value in options):
            options+=["--mode","ez"]
        while True:
            current=datetime.now(tz)
            target=current.replace(hour=8,minute=0,second=0,microsecond=0)
            if target<=current:
                target+=timedelta(days=1)
            while datetime.now(tz)<target:
                time.sleep(min(60,max(0,(target-datetime.now(tz)).total_seconds())))
            code=max(code,main(options,env))
    except KeyboardInterrupt:
        return code


if __name__=="__main__":
    raise SystemExit(main())
