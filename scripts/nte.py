#!/usr/bin/env python3
# name: 塔吉多游戏签到与奖励状态
# cron: 0 1 * * *
# SPDX-License-Identifier: MIT
# Sources: Candy-QAQ/NTE-Auto-Sign and SkyBlue997/tjd-daily.
# Copyright (c) 2023 xxyz30
# Copyright (c) 2026 海空蒼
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
"""使用本人从塔吉多官方活动页取得的 H5 会话办理游戏签到和奖励查询。

原 TJD 每天 02:24 的任务改用本脚本的 --mode tjd。
"""
from __future__ import annotations
# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end

import argparse
from contextlib import contextmanager
from datetime import datetime
import fcntl
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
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

TITLE = "塔吉多游戏签到与奖励状态"
CATALOG = "6919295133257387"
BASE = "https://bbs-api.tajiduo.com"
ORIGIN = "https://webstatic.tajiduo.com"
DEFAULT_TZ = ZoneInfo("Asia/Shanghai")
TRUE = {"1", "true", "yes", "on"}
FALSE = {"", "0", "false", "no", "off"}
COUNTS = ("success", "alreadyComplete", "skipped", "failed")
ICON = {"success":"✅", "alreadyComplete":"☑️", "skipped":"⏭️", "failed":"❌"}

def notice_selected(env):
    mode = env.get("QINGLONG_NOTIFY", "").strip().lower()
    if mode in TRUE:
        return True
    if mode in FALSE - {""} or mode not in {"", "auto"}:
        return False
    identities = (CATALOG, TITLE, "nte", "nte.py", "scripts/nte.py", "e096ba77bcda7172", "tjd_daily.py", "scripts/tjd_daily.py")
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
    child_env = {key:value for key,value in env.items()
                 if not key.upper().startswith(("NTE_", "TJD_", "TGD_", "TAJIDUO_")) and key.upper() != "TOKEN"}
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
    """Sanitized configuration or business failure."""


class ServiceStop(SafeError):
    """The platform requires authentication or requests that clients pause."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ServiceStop("塔吉多要求重新登录，请在官方页面办理")


class Arguments(argparse.ArgumentParser):
    def error(self, _message):
        raise SafeError("命令行参数无效，请查看 --help")


def log(message):
    print(f"[{datetime.now(DEFAULT_TZ):%H:%M:%S}] {message}",flush=True)


def flag(env,key):
    value=env.get(key,"").strip().lower()
    if value in TRUE:
        return True
    if value in FALSE:
        return False
    raise SafeError(f"{key} 必须为布尔值")


def perform(stats,name,process,details=None):
    began=time.monotonic()
    stage=f"阶段 {sum(stats.values())+1} · {name}"
    log(f"⏳ {stage} 开始")
    state,reason="failed","未确认业务"
    try:
        state,reason,result=process()
        return result
    except SafeError as error:
        reason=str(error)
        raise
    finally:
        stats[state]+=1
        if details is not None:
            details.append(f"{ICON[state]} {stage} · {reason}")
        log(f"{ICON[state]} {stage}；{reason}；耗时 {time.monotonic()-began:.3f} 秒")


def call(endpoint, token, fields, write=False):
    if endpoint not in {"signin/state","sign/rewards","sign"} or write != (endpoint=="sign"):
        raise SafeError("仅支持已核对的塔吉多官网游戏路由")
    url=f"{BASE}/apihub/awapi/{endpoint}"
    headers={"Accept":"application/json","Authorization":token,"Origin":ORIGIN,"Referer":ORIGIN+"/"}
    body=None
    if write:
        headers["Content-Type"]="application/json"
        body=json.dumps(fields,separators=(",",":")).encode("utf-8")
    else:
        url+="?"+urlencode(fields)
    request=Request(url,data=body,headers=headers,method="POST" if write else "GET")
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(request,timeout=20) as result:
            status=result.status
            raw=result.read(262_145)
    except HTTPError as error:
        status=error.code
        error.close()
        raw=b""
    except (OSError,URLError):
        raise SafeError("官网请求失败或超时") from None
    if status in {401,402,403,412,418,429,503}:
        raise ServiceStop(f"塔吉多 HTTP {status}，请在官方页面核对会话或服务状态")
    if len(raw)>262_144:
        raise SafeError("官网回执超过大小限制")
    if raw.lstrip().startswith(b"<"):
        raise ServiceStop("服务返回登录或验证页面")
    try:
        payload=json.loads(raw)
    except (ValueError,UnicodeError,RecursionError):
        raise SafeError("官网回执无法解析") from None
    if not isinstance(payload,dict):
        raise SafeError("官网回执结构无效")
    code=payload.get("code")
    text=payload.get("message") or payload.get("msg")
    if str(code) in {"401","402","403","429","503","4011"} or (
        isinstance(text,str) and re.search(r"验证码|安全验证|重新登录|登录失效|限流|请求频繁|风控|captcha",text,re.I)
    ):
        raise ServiceStop("塔吉多要求会话验证或限制访问")
    if write and status==200 and code==5052:
        return code,payload.get("data")
    if status!=200 or type(code) is not int or code!=0 or payload.get("ok") is False:
        raise SafeError("官网未确认业务回执")
    return code,payload.get("data")


def game_state(token, game):
    _,info=call("signin/state",token,{"gameId":game})
    if not isinstance(info,dict):
        raise SafeError("官方游戏签到状态缺失")
    signed=info.get("todaySign")
    days=info.get("days")
    if type(signed) not in {bool,int} or signed not in {0,1} or type(days) is not int or days<0:
        raise SafeError("官方游戏签到状态或连签天数无效")
    return bool(signed),days


def ledger_path(env):
    configured = env.get("TAJIDUO_STATE_FILE", "").strip()
    return Path(configured).expanduser() if configured else Path(__file__).with_name(".tajiduo_h5_state.json")


def save_sign_ledger(path, day, pending):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({"day":day,"submitted":sorted(pending)},stream,separators=(",",":"))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)


@contextmanager
def protect_sign(path, scopes):
    lock = path.with_name(path.name + ".lock")
    try:
        with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR, 0o600), "rb") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            day = datetime.now(DEFAULT_TZ).date().isoformat()
            record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            if not isinstance(record, dict):
                raise ValueError
            seen = record.get("submitted",[]) if record.get("day")==day else []
            if not isinstance(seen,list) or any(not isinstance(key,str) for key in seen):
                raise ValueError
            digests = {hashlib.sha256(json.dumps(scope).encode()).hexdigest() for scope in scopes}
            if not digests.isdisjoint(seen):
                raise SafeError("今日已有签到请求，状态尚未确认；请在官方活动页核对")
            save_sign_ledger(path,day,set(seen)|digests)
            yield
    except (OSError,ValueError,RecursionError):
        raise SafeError("本地签到记录不可用，停止提交") from None


def game_sign(token,game,roles,signed,path,scopes):
    if signed:
        return "alreadyComplete","官方游戏状态为今日已签到",None
    if len(roles)!=1:
        return "skipped","本人需提供唯一绑定角色；请在官方活动页确认",None
    with protect_sign(path,scopes):
        code,_=call("sign",token,{"gameId":game,"roleId":roles[0]},write=True)
        confirmed,days=game_state(token,game)
    if not confirmed:
        raise SafeError("单次提交后的官方状态未确认已签")
    if code==5052:
        return "alreadyComplete","官方状态复核已签到",days
    return "success","单次签到及官方状态复核成功",days


def game_rewards(token,game,roles,days):
    fields={"gameId":game}
    if len(roles)==1:
        fields["roleId"]=roles[0]
    _,data=call("sign/rewards",token,fields)
    if isinstance(data,dict):
        data=next((data[key] for key in ("items","rewards","list") if isinstance(data.get(key),list)),None)
    if not isinstance(data,list) or any(not isinstance(item,dict) for item in data):
        raise SafeError("官方游戏奖励回执结构无效")
    reward=data[days-1] if 0<days<=len(data) else {}
    title=next((reward[key] for key in ("name","itemName","title") if isinstance(reward.get(key),str)), "")
    title=re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]"," ",title).strip()
    if any(secret in title for secret in (re.sub(r"^Bearer\s+","",token,flags=re.I),*roles) if secret) or re.search(
        r"(?<!\d)1[3-9]\d{9}(?!\d)|(?:authorization|token|cookie)\s*[:=]",title,re.I,
    ):
        title=""
    title=title[:80]
    quantity=next((reward[key] for key in ("num","count","quantity") if type(reward.get(key)) is int),None)
    detail=f"奖励列表 {len(data)} 项"
    if title:
        detail+=f"；对应奖励 {title}"+(f" ×{quantity}" if quantity is not None and quantity>=0 else "")
    return "success",detail,None


def text(value):
    if value is None:
        return ""
    if type(value) not in {str,int}:
        raise SafeError("账号字段格式无效")
    result=str(value).strip()
    if any(ord(char)<32 or ord(char)==127 for char in result):
        raise SafeError("账号字段包含无效字符")
    return result


def keys(values):
    if isinstance(values,list):
        fields=values
    else:
        fields=text(values).split(",")
    parsed=tuple(dict.fromkeys(text(item) for item in fields if text(item)))
    if any(not re.fullmatch(r"[0-9]{1,25}",item) for item in parsed):
        raise SafeError("游戏和角色编号必须是官方数字编号")
    return parsed


def parse_nte(env):
    raw=env.get("NTE_TOKEN","").strip() or env.get("TOKEN","").strip()
    for line in raw.splitlines():
        line=line.strip()
        if not line:
            continue
        if not line.startswith(("{","[")):
            yield {"refreshToken":line}
        else:
            try:
                yield json.loads(line)
            except (ValueError,RecursionError):
                yield None


def parse_canonical(env, profile, chosen_account):
    default_source = "nte" if profile=="all" else profile
    for line in env.get("TAJIDUO_ACCOUNTS","").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row,dict) or row.get("mode") not in ("nte","tjd","both"):
                raise ValueError
        except (ValueError,RecursionError):
            yield (default_source,None)
            continue
        mode = row["mode"]
        if profile!="all" and mode not in (profile,"both"):
            continue
        if chosen_account and row.get("name")!=chosen_account:
            continue
        if not row.get("accessToken") or not row.get("gameId"):
            yield (default_source,None)
            continue
        yield (profile if profile!="all" else "tjd" if mode=="tjd" else "nte",row)


def load_tjd(env, path):
    raw=env.get("TJD_ACCOUNTS","").strip()
    if raw:
        try:
            result=json.loads(raw)
            return result if isinstance(result,list) else [result]
        except (ValueError,RecursionError):
            results=[]
            for line in raw.splitlines():
                if line.strip():
                    try:
                        results.append(json.loads(line))
                    except (ValueError,RecursionError):
                        results.append(None)
            return results
    if env.get("TJD_TOKEN","").strip():
        optional={key:env.get(f"TJD_{key.upper()}","").splitlines() for key in ("uid","name","deviceid")}
        tokens=[item.strip() for item in env["TJD_TOKEN"].splitlines() if item.strip()]
        return [
            {"token":token,**{key:values[index] for key,values in optional.items() if index<len(values)}}
            for index,token in enumerate(tokens)]
    if not path.is_file():
        return []
    try:
        with path.open("rb") as file:
            raw=file.read(1_048_577)
        if len(raw)>1_048_576:
            raise ValueError
        data=json.loads(raw)
        result=data.get("accounts",[data]) if isinstance(data,dict) else data
        if not isinstance(result,list):
            raise ValueError
        return result
    except (OSError,ValueError,UnicodeError,RecursionError):
        raise SafeError("原 TJD 本地配置格式不符") from None


def account(row,source,env):
    if not isinstance(row,dict):
        raise SafeError("账号须使用旧版会话或单行 JSON 对象")
    token=text(row.get("accessToken") or row.get("access_token") or row.get("Authorization")
               or (row.get("token") if source=="tjd" else ""))
    if token and not token.isascii():
        raise SafeError("本人 H5 会话格式无效")
    refresh=text(row.get("refreshToken") or (row.get("token") if source=="nte" else ""))
    cloud=row.get("cloud") or {}
    if not isinstance(cloud,dict):
        raise SafeError("旧云异环账户需使用 JSON 对象")
    cloud_token=text(row.get("cloudToken") or row.get("cloud_token") or cloud.get("token"))
    cloud_user=text(row.get("cloudUserId") or row.get("cloud_user_id") or row.get("cloudUid") or cloud.get("userId") or cloud.get("uid"))
    if bool(cloud_token)!=bool(cloud_user):
        raise SafeError("旧云异环账号字段需成对填写")
    if not (token or refresh or cloud_token):
        raise SafeError("缺少本人 H5 会话或旧配置字段")
    possible_games=keys(row.get("gameId") or row.get("game_id") or env.get("TGD_GAME_ID") or
                        env.get("TGD_SIGN_GAME_IDS") or "1289")
    if len(possible_games)!=1:
        raise SafeError("请为本账号明确设置唯一 gameId；自动切换游戏编号已停止")
    roles=keys(row.get("roleIds") or row.get("role_ids") or row.get("roleId") or "")
    if env.get("TGD_ROLE_IDS"):
        roles=tuple(dict.fromkeys([*roles,*keys(env["TGD_ROLE_IDS"])]))
    user=text(row.get("uid"))
    return dict(token=token,refresh=bool(refresh),cloud=bool(cloud_token),cloud_id=cloud_user,
                game=possible_games[0],roles=roles,user=user)


def actions(env,args,source):
    if args.only:
        return {args.only}
    return set(("signin","gamesign") if source=="nte" else (
        part for item in env.get("TJD_TASKS","signin,gamesign,browse").split(",") if (part:=item.strip())))


MANUAL = {
    "signin":"社区签到和币值请在塔吉多官方任务中心办理",
    "browse":"请在官方社区按本人实际阅读办理",
    "like":"请在官方界面由本人选择内容和点赞",
    "share":"请在官方界面由本人有意选择分享目标",
}


def describe(stats,prefix,label,reason,details):
    perform(stats,f"{prefix} {label}",lambda:("skipped",reason,None),details)


def main(argv=None, env=None):
    env=os.environ if env is None else env
    began=time.monotonic()
    started=datetime.now(DEFAULT_TZ)
    dry=any(env.get(key,"").strip().lower() in TRUE for key in ("TAJIDUO_DRY_RUN","NTE_DRY_RUN","TJD_DRY_RUN"))
    config_error=""
    profile=""
    rows=[]
    try:
        parser=Arguments(description=__doc__)
        parser.add_argument("--mode",choices=("scheduled","nte","tjd","all"),default="nte",
                            help="默认处理原 NTE 排期；原 TJD 排期使用 --mode tjd")
        parser.add_argument("--only",choices=("status","signin","gamesign","browse","like","share"))
        parser.add_argument("--config",default=str(Path(__file__).with_name("tjd_config.json")))
        parser.add_argument("--account")
        parser.add_argument("--no-notify",action="store_true")
        parser.add_argument("--loop",type=int,default=0)
        args=parser.parse_args(argv)
        switches={name:flag(env,name.upper()+"_DRY_RUN") for name in ("nte","tjd")}
        profile="nte" if args.mode=="scheduled" else args.mode
        dry=flag(env,"TAJIDUO_DRY_RUN") or any(switches[name] for name in (("nte","tjd") if profile=="all" else (profile,)))
        if args.loop<0 or env.get("TJD_SHARE_PLATFORM","qq") not in {"qq","wechat","timeline","wb"}:
            raise SafeError("旧间隔或分享平台参数无效")
        rows.extend(parse_canonical(env,profile,args.account if profile!="nte" else None))
        if profile in {"nte","all"}:
            rows.extend(("nte",row) for row in parse_nte(env))
        if profile in {"tjd","all"}:
            selected=load_tjd(env,Path(args.config).expanduser())
            if args.account:
                selected=[row for row in selected if isinstance(row,dict) and row.get("name")==args.account]
            rows.extend(("tjd",row) for row in selected)
        if not rows:
            raise SafeError("所选模式缺少配置账号")
        allowed={"status","gamesign",*MANUAL}
        for source,_ in rows:
            requested=actions(env,args,source)
            if not requested or requested-allowed:
                raise SafeError("旧 TJD_TASKS 含无效动作")
    except SafeError as error:
        config_error=str(error)
    log(f"🚀 {TITLE}；开始时间 {started.isoformat(timespec='seconds')}；模式 {profile or '无计划'}；"
        f"{'断网预演' if dry else '官网本人会话'}；账号 {len(rows)}")
    setup_elapsed=time.monotonic()-began
    if config_error:
        log(f"❌ 阶段 运行配置；{config_error}；耗时 {setup_elapsed:.3f} 秒")
        log(f"📋 账号处理未开始；进度 0/{len(rows)} (0%)")
    else:
        log(f"✅ 阶段 运行配置；模式和账号已加载；耗时 {setup_elapsed:.3f} 秒")
    if env.get("NTE_TOKEN_CACHE","").strip().lower() not in FALSE:
        log("⏭️ 旧令牌轮换缓存不读取及写回，请由本人在官方客户端更新会话")
    blocked=False
    seen=set()
    results=[]
    prepared=[]
    if not config_error:
        for index,(source,row) in enumerate(rows,1):
            try:
                value,error=account(row,source,env),""
            except SafeError as problem:
                value,error=None,str(problem)
            prepared.append((index,source,value,error))
    # A manual-only alias must not suppress the same user's complete H5 configuration.
    prepared.sort(key=lambda item: -int(bool(item[2] and item[2]["token"] and len(item[2]["roles"])==1)))
    for ordinal,(index,source,configured,input_error) in enumerate(prepared,1):
        account_at=time.monotonic()
        stats=dict.fromkeys(COUNTS,0)
        details=[]
        entry={"account":index,"status":"failed","tasks":stats,"details":details}
        results.append(entry)
        prefix=f"账号 {index}"
        log(f"╭─ 👤 {prefix} · 当前处理 {ordinal}/{len(prepared)} · {source} 模式")
        try:
            if blocked:
                describe(stats,prefix,"授权状态","要求验证后本账号未启动",details)
                entry["status"]="skipped"
                continue
            def input_check():
                if input_error:
                    raise SafeError(input_error)
                return "success","已有配置格式通过",configured
            credentials=perform(stats,f"{prefix} 本地参数",input_check,details)
            token=credentials["token"]
            game=credentials["game"]
            roles=credentials["roles"]
            requested=actions(env,args,source)
            scopes=set()
            if token and requested.intersection({"gamesign","status"}):
                scopes.add(("token",re.sub(r"^Bearer\s+","",token,flags=re.I),game))
                if credentials["user"]:
                    scopes.add(("uid",credentials["user"],game))
            if credentials["cloud"]:
                cloud_scope=("cloud",credentials["cloud_id"])
                if cloud_scope not in seen:
                    describe(stats,prefix,"云异环","在官方云异环查看时长、VIP 与待领资格",details)
                    seen.add(cloud_scope)
            if scopes and not scopes.isdisjoint(seen):
                describe(stats,prefix,"授权会话","同一游戏会话或账号已处理",details)
                entry["status"]="duplicate"
                continue
            seen.update(scopes)
            for mode,reason in MANUAL.items():
                if mode in requested:
                    describe(stats,prefix,mode,reason,details)
            if not requested.intersection({"gamesign","status"}):
                entry["status"]="dry-run" if dry else "manual"
                continue
            if not token:
                describe(stats,prefix,"游戏页会话","请在塔吉多官网游戏活动页正常登录并单独提供本人 accessToken",details)
                entry["status"]="dry-run" if dry else "manual"
                continue
            if dry:
                describe(stats,prefix,"游戏签到与奖励","断网预演，未请求状态、签到或奖励",details)
                entry["status"]="dry-run"
                continue
            def read_state():
                signed,days=game_state(token,game)
                label="今日已签到" if signed else "今日待签到"
                return "success",f"官方当前签到状态已核对，{label}，当前累计 {days} 天",(signed,days)
            signed,days=perform(stats,f"{prefix} 游戏签到状态",read_state,details)
            needs_role="gamesign" in requested and not signed and len(roles)!=1
            if "gamesign" in requested:
                confirmed_days=perform(stats,f"{prefix} 游戏签到",
                                       lambda:game_sign(token,game,roles,signed,ledger_path(env),scopes),details)
                if confirmed_days is not None:
                    days=confirmed_days
            perform(stats,f"{prefix} 奖励列表",lambda:game_rewards(token,game,roles,days),details)
            entry["status"]="manual" if needs_role else "success"
        except ServiceStop as problem:
            blocked=True
            log(f"❌ {prefix}；{problem}")
        except SafeError as problem:
            log(f"❌ {prefix}；{problem}")
        except Exception:
            log(f"❌ {prefix}；未确认业务结果")
        finally:
            elapsed=round(time.monotonic()-account_at,3)
            entry["durationSeconds"]=elapsed
            log(f"╰─ 📋 {prefix}；任务总数 {sum(stats.values())}；成功 {stats['success']}；已完成 {stats['alreadyComplete']}；"
                f"跳过 {stats['skipped']}；失败 {stats['failed']}；耗时 {elapsed:.3f} 秒；"
                f"进度 {ordinal}/{len(prepared)} ({ordinal*100//len(prepared)}%)")
    accounts_total={state:sum(i["status"]==state for i in results) for state in
                    ("success","manual","dry-run","failed","skipped","duplicate")}
    stats_total={key:sum(row["tasks"][key] for row in results) for key in COUNTS}
    code=int(bool(config_error or accounts_total["failed"]))
    status=("configuration-error" if config_error else "service-stopped" if blocked else
            ("partial-failure" if accounts_total["success"] else "failure") if code else
            "dry-run" if dry else "skipped" if not profile else "success" if accounts_total["success"] else "manual-required")
    totals=(f"任务总数 {sum(stats_total.values())}；成功 {stats_total['success']}；已完成 {stats_total['alreadyComplete']}；"
            f"跳过 {stats_total['skipped']}；失败 {stats_total['failed']}")
    counts=(f"账号总数 {len(rows)}；成功 {accounts_total['success']}；需官方办理 {accounts_total['manual']}；"
            f"跳过 {accounts_total['skipped']+accounts_total['duplicate']}；失败 {accounts_total['failed']}；预演 {accounts_total['dry-run']}")
    tail,_=random_text(dry_run=dry or blocked or not bool(profile) or bool(config_error),timeout=3)
    log("⏳ 阶段 通知汇总开始")
    notice_at=time.monotonic()
    summary_lines=[status,totals,counts,*(f"{ICON[key]} {count}" for key,count in stats_total.items())]
    for entry in results:
        summary_lines.extend([f"账号 {entry['account']} · {entry['status']}",*entry["details"]])
    report="\n".join([*summary_lines,tail])
    notification=notice(env,report,dry) if (profile and not config_error and not args.no_notify) else "skipped"
    log(f"📨 阶段 通知汇总；{notification}；耗时 {time.monotonic()-notice_at:.3f} 秒")
    log("📊 "+totals)
    log("📊 "+counts)
    for key,count in stats_total.items():
        log(f"{ICON[key]} {count}")
    ended=datetime.now(DEFAULT_TZ)
    log(f"🏁 完成时间 {ended.isoformat(timespec='seconds')}；状态 {status}；总耗时 {time.monotonic()-began:.3f} 秒")
    print("TASK_SUMMARY="+json.dumps(dict(status=status,mode=profile,accounts=len(rows),accountStatistics=accounts_total,
                                        tasks=stats_total,results=results,notification=notification,exitCode=code),
                                     ensure_ascii=False,separators=(",",":")),flush=True)
    print(tail,flush=True)
    if config_error or dry or blocked or not profile or not args.loop:
        return code
    try:
        options=[]
        raw=iter(argv if argv is not None else sys.argv[1:])
        for value in raw:
            if value=="--loop":
                next(raw,None)
            elif value=="--mode":
                next(raw,None)
            elif not value.startswith(("--loop=","--mode=")):
                options.append(value)
        options.extend(("--mode",profile))
        while True:
            time.sleep(args.loop)
            status=main(options,env)
            if status:
                return status
    except KeyboardInterrupt:
        return code


if __name__=="__main__":
    raise SystemExit(main())
