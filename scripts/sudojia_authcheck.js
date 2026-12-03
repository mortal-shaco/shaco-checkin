#!/usr/bin/env node
// name: 多合一账号失效检测
// cron: 32 12,21 * * *
'use strict';
// qinglong-notification-policy: begin
process.env.QINGLONG_NOTIFY = '0';
// qinglong-notification-policy: end
// SPDX-License-Identifier: MIT

const {execFile} = require('node:child_process');
const {existsSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const {tmpdir} = require('node:os');
const https = require('node:https');
const path = require('node:path');

const ICON = {success: '✅', skipped: '⏭️', failed: '❌', 'dry-run': '⏭️'};
const SERVICE_LIMIT = /验证码|人机验证|安全验证|风控|请求频繁|操作频繁|稍后再试|captcha|too many requests/i;

class CheckinError extends Error {
  constructor(message, stop = false) {
    super(message);
    this.stop = stop;
  }
}

async function sendCheckinSummary(title, summary, dryRun, credentialName) {
  if (dryRun) return 'dry-run';
  if (['0', 'false', 'no', 'off'].includes((process.env.QINGLONG_NOTIFY || '1').trim().toLowerCase())) return 'disabled';
  const dirs = [process.env.QINGLONG_NOTIFY_DIR, '/ql/data/scripts', '/ql/scripts'].filter(Boolean);
  const file = dirs.map(dir => path.resolve(dir, 'sendNotify.js')).find(existsSync);
  if (!file) return 'unavailable';
  const sender = 'const [file, title, body] = process.argv.slice(1); Promise.resolve().then(() => require(file).sendNotify(title, body)).then(result => { if (result === false) process.exitCode = 1; }).catch(() => { process.exitCode = 1; });';
  const env = {...process.env};
  for (const key of [credentialName].flat().filter(Boolean)) delete env[key];
  return new Promise(resolve => {
    execFile(process.execPath, ['-e', sender, file, title, summary], {timeout: 20_000, killSignal: 'SIGKILL', env},
      error => resolve(error ? 'failed' : 'sent'));
  });
}

function log(message) {
  console.log(`[${new Date().toISOString()}] ${message}`);
}

function checkServiceMessage(message) {
  if (SERVICE_LIMIT.test(String(message || ''))) throw new CheckinError('服务要求人工验证或限制操作，已停止', true);
}

function requestJson(url, {method = 'GET', headers = {}, body} = {}) {
  const payload = typeof body === 'string' ? body : body === undefined ? undefined : JSON.stringify(body);
  return new Promise((resolve, reject) => {
    const request = https.request(url, {method, headers: payload === undefined ? headers
      : {...headers, 'Content-Length': Buffer.byteLength(payload)}}, response => {
      if ([403, 412, 418, 429, 503].includes(response.statusCode)) {
        reject(new CheckinError(`服务限制操作（HTTP ${response.statusCode}）`, true));
        response.resume();
        return;
      }
      if (response.statusCode < 200 || response.statusCode >= 300) {
        reject(new CheckinError(`接口未确认请求（HTTP ${response.statusCode}）`));
        response.resume();
        return;
      }
      const parts = [];
      let bytes = 0;
      response.on('data', chunk => {
        bytes += chunk.length;
        if (bytes > 1_048_576) {
          reject(new CheckinError('响应超过读取上限'));
          request.destroy();
        } else {
          parts.push(chunk);
        }
      });
      response.on('error', () => reject(new CheckinError('响应读取失败')));
      response.on('end', () => {
        const raw = Buffer.concat(parts).toString('utf8');
        try {
          const reply = JSON.parse(raw);
          if (!reply || typeof reply !== 'object' || Array.isArray(reply)) throw new CheckinError('响应结构无效');
          checkServiceMessage(reply.message ?? reply.msg ?? reply.respMsg ?? reply.Msg);
          resolve(reply);
        } catch (error) {
          if (error instanceof CheckinError) {
            reject(error);
          } else {
            try { checkServiceMessage(raw); } catch (message) { reject(message); return; }
            reject(new CheckinError('接口未返回符合约定的 JSON 响应'));
          }
        }
      });
    });
    request.setTimeout(15_000, () => request.destroy());
    request.on('error', () => reject(new CheckinError('网络异常或超时')));
    request.on('close', () => reject(new CheckinError('连接已关闭')));
    request.end(payload);
  });
}

// qinglong-random-text: begin
async function qinglongRandomText({fallbacks = [], dryRun = false, timeoutMs = 8000, maxLength = 280} = {}) {
  const local = [
    '保持热爱，奔赴山海。',
    '一路向前，沿途都是风景。',
    '今天也是元气满满的一天。',
    '心中有方向，脚下有力量。',
    '享受旅程，也享受抵达。',
  ];
  const oneLine = value => typeof value === 'string'
    ? value.replace(/[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+/g, ' ').trim() : '';
  const length = value => Array.from(value).length;
  const fallback = error => {
    const custom = fallbacks.map(oneLine).filter(value => value && length(value) <= maxLength && !value.startsWith('TASK_SUMMARY='));
    const values = custom.length ? custom : local.map(value => Array.from(value).slice(0, maxLength).join(''));
    return {text: values[Math.floor(Math.random() * values.length)], error};
  };
  if (dryRun) return fallback('断网预演');

  try {
    const https = typeof require === 'function' ? require('node:https') : await import('node:https');
    const payload = await new Promise((resolve, reject) => {
      let timer;
      const fail = error => {
        clearTimeout(timer);
        reject(error);
      };
      const req = https.get('https://v1.hitokoto.cn/?encode=json', {
        headers: {'Accept': 'application/json', 'User-Agent': 'qinglong-random-text/1.0'},
      }, response => {
        if (response.statusCode !== 200) {
          fail(new Error('HTTP ' + response.statusCode));
          response.destroy();
          return;
        }
        const chunks = [];
        let size = 0;
        response.on('data', chunk => {
          size += chunk.length;
          if (size <= 16384) {
            chunks.push(chunk);
          } else {
            fail(new Error('文案接口响应超过 16 KiB'));
            response.destroy();
          }
        });
        response.on('end', () => {
          clearTimeout(timer);
          try {
            resolve(JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(Buffer.concat(chunks))));
          } catch {
            reject(new Error('文案接口未返回有效 JSON'));
          }
        });
        response.on('error', () => fail(new Error('文案网络请求失败')));
        response.on('aborted', () => fail(new Error('文案响应中断')));
      });
      req.on('error', () => fail(new Error('文案网络请求失败')));
      timer = setTimeout(() => {
        fail(new Error('文案请求超时'));
        req.destroy();
      }, timeoutMs);
    });
    const text = oneLine(payload?.hitokoto);
    if (!text || text.startsWith('TASK_SUMMARY=')) return fallback('接口未返回有效文案');
    const author = oneLine(payload.from_who);
    const source = oneLine(payload.from);
    const attributed = author && source ? `${text} —— ${author}《${source}》`
      : source ? `${text} ——《${source}》` : author ? `${text} —— ${author}` : text;
    if (length(attributed) > maxLength) return fallback(`接口文案超过 ${maxLength} 字`);
    return {text: attributed, error: null};
  } catch (error) {
    return fallback(error instanceof Error && !('code' in error) ? error.message : '文案网络请求失败');
  }
}
// qinglong-random-text: end

const AUTH_TITLE = '多合一账号失效检测';
const LEGACY_SERVICES = new Map([
  ['ALL_GIRLS_TOKEN', '所有女生'], ['AMX_TOKEN', '安慕希'], ['BW_TEA_TOKEN', '霸王茶姬'], ['FN_NAS_COOKIE', '飞牛私有云'],
  ['GYJ_TOKEN', '国乐酱酒'], ['HGF_COOKIE', '厚工坊'], ['HLZJ_UNID', '海澜之家游戏'], ['HZHFP_TOKEN', '媓钻护肤品'],
  ['INSTAX_TOKEN', '玩拍由我俱乐部'], ['JINDIAN_TOKEN', '金典有机生活+'], ['JLC_TOKEN', '嘉立创'], ['KOZBS_TOKEN', '植白说官方商城'],
  ['KTGZS_TOKEN', '开天工作室'], ['KURO_TOKEN', '库街区'], ['LAOBAN_OPENID', '老板电器服务微商城'], ['LONG_FOR_TOKEN', '龙湖天街'],
  ['MALLCOO_TOKEN', '欣都龙城'], ['MAWUW_TOKEN', '馬伍旺饮料厂'], ['MIDEA_COOKIE', '美的会员'], ['MOTO_TOKEN', '摩托范'],
  ['NFHK_COOKIE', '南方航空'], ['PANG_GE_TOKEN', '胖哥俩肉蟹煲'], ['PPX_COOKIE', '皮皮世界'], ['SHUI_FEI_COOKIE', '水费易'],
  ['TEBU_JSON', '特步会员中心'], ['TIE_BA_COOKIE', '贴吧'], ['V2EX_COOKIE', 'V2EX'], ['XINXI_TOKEN', '心喜'],
  ['XPFARM_TOKEN', '兴攀农场'], ['ZNDS_COOKIE', '智能电视'], ['ZX_ICE_TOKEN', '甄稀冰淇淋'],
]);

const VERIFIED = new Map([
  ['ALL_GIRLS_TOKEN', ['sudojia_allgirls.js', 'e8776198aafad33e']],
  ['AMX_TOKEN', ['sudojia_amx.js', '2afe8ef7e443b92b', '--legacy-auth-check', 'AMX_LEGACY_TOKEN']],
  ['BW_TEA_TOKEN', ['sudojia_bwtea.js', '5d764238c373f4ce']],
  ['FN_NAS_COOKIE', ['fnnasclub.py', 'b5b4289ee7ca4222']],
  ['HZHFP_TOKEN', ['sudojia_hzhfp.js', '400481011873c4b0']],
  ['INSTAX_TOKEN', ['sudojia_instax.js', 'e229880f6ad33d6f']],
  ['JINDIAN_TOKEN', ['sudojia_jindian.js', '1ee8bcd72ce624b6']],
  ['JLC_TOKEN', ['sudojia_jlc_yj.js', '38602005c4e13646']],
  ['KOZBS_TOKEN', ['sudojia_kozbs.js', '34763140840b492a']],
  ['KTGZS_TOKEN', ['sudojia_ktgzs.js', '3c1b078ac7332577']],
  ['KURO_TOKEN', ['kurobbs_sign.py', '7f6af4cafcff2aaf']],
  ['LONG_FOR_TOKEN', ['longhu.py', 'b4130175dc0a855e', '--legacy-auth-check', 'LONGHU_RYH_TOKEN']],
  ['MOTO_TOKEN', ['sudojia_moto.js', '2e1e25aaedb9b2c3']],
  ['NFHK_COOKIE', ['sudojia_nfhk.js', '8c6a0abab760b1dc']],
  ['MALLCOO_TOKEN', ['sudojia_mallcoo.js', '7817ed50f25e649b']],
  ['MAWUW_TOKEN', ['sudojia_mawuwang.js', '125dbe5e1b6b8274']],
  ['MIDEA_COOKIE', ['sudojia_midea.js', '4d2bfc3b3a861962']],
  ['PANG_GE_TOKEN', ['sudojia_pangge.js', '75d3da7186c8c51b']],
  ['SHUI_FEI_COOKIE', ['sudojia_shuifei.js', '0aecb3979149b2cc']],
  ['TEBU_JSON', ['sudojia_tebu.js', 'a2b79c7df4dc31e7', '--legacy-auth-check']],
  ['TIE_BA_COOKIE', ['task_98d86c7c.js', '98d86c7c8da22e52']],
  ['V2EX_COOKIE', ['sudojia_v2ex.js', '705cf315f5da6907']],
  ['XINXI_TOKEN', ['sudojia_xinxi.js', '83f21cfa63eab18f']],
  ['ZNDS_COOKIE', ['sudojia_znds.js', 'e69a67d8a3d7b7a9']],
  ['ZX_ICE_TOKEN', ['sudojia_zxice.js', 'eb4b0810d476bc5e']],
]);

// qinglong-authcheck-pins: begin
const READ_ONLY_SHA256 = new Map([
  ['0aecb3979149b2cc', ['090bd542c1362353082ef4d0955adc808a4add579d384d9fe28b6e8a02ffeb18', '54efcd90b4f1ef172e9bf9e069fb8ba91b128afb65750cc7f869d3bd3fe8d985']],
  ['125dbe5e1b6b8274', ['eead311b863b699b5dcf8238aa70744510c240d735866e9d7b6cf4cfefd68b76', '03a43330e9f20e7846e60402932968c43bd84f5fc7ae846a8d4bc94c53e79b1b']],
  ['1ee8bcd72ce624b6', ['057dd4efb559e03de66476e389ff9a7672a69258c25c7ee2b23597ec560ed584', '0b87a7993da0206bd5da482d430c6253b286b9fd69066080bf2588e214516f90']],
  ['2afe8ef7e443b92b', ['7d5635acaccf06e687ed43f165c807767fe9f711b52ec0f4236fdbb689546e53', '39101985917fb0d1d7f16ac44e65b1e3fda76af8c19730eb72f4c150bc41c380']],
  ['2e1e25aaedb9b2c3', ['043657ca734340aad75d48a1761d33a1db729c5900826aaabdec8c55d928a462', 'aaf99f3e835266da92287ac5a532c22bc747f738c170cca4fe8fbab24a706089']],
  ['34763140840b492a', ['dc4e054dac36d0cff97c472774bafa0b3fc8e6b0403a501bd5a782bb1b5c936c', '62a4c6a275faa594eec5bc612ea45fc0c948d093d15630a73b43733dc025c102']],
  ['38602005c4e13646', ['c039dccd657ebc25d1e6bbcc224bdf9e0807d21663720b4f4a1ba12142a44c4b', 'e37541a6270e75ce3271f0b9daa4c44a01569b1255df4158beb020a44955d76a']],
  ['3c1b078ac7332577', ['b87abf318afd17851fe34ecc55750e719f78d1e49bd01dc9573605d96c835642', 'a99adad331d17461c34fdf819794389dd5732927289e20b8d2183587d56e12cc']],
  ['400481011873c4b0', ['500e69eb2403a31ab094f96aa5a016a7751f65e1eda26822204f93aba2b7738e', 'f295e1bd066d86872cd063de349fadc59a72aae110d85b2836ea866c0c4555a1']],
  ['4d2bfc3b3a861962', ['02c0120a9784741bb127aa36be6ba1d99cc921fb478a606b7cc9d5055832a941', '12bf439b9bdaeecc8dd813c6a3cb98d0df8567ffb27cb77d0497f86fb14a9497']],
  ['5d764238c373f4ce', ['e83909669c562610b1d961ebbcb19122b9e44ed00587f7bd237ab818f1d10ebe', '94830719cce7e0301f01a6a35b4fb35c722cef7f1e95751f6c5be6555e74e6de']],
  ['705cf315f5da6907', ['7399b83049da4b9f4dc8937f6ab3105afb67b2d9734f472027503fed95359829', '644136a229a3dc5894b384bca857ed01664bd3ee594c4f17b7ff24ed9cbac692']],
  ['75d3da7186c8c51b', ['301d43cce00398c3ff85d7217eed030a61e019c13dca04d6c9bd151f60cdec65', 'fe4cdefb9a6f639b92576c7dee04e69a105d9aa55c527b3233a8f42f34b34d40']],
  ['7817ed50f25e649b', ['ba9ba800500fe04b70d31132d536a5dae56cd06277f231ee4bf1da45237e13c6', '9a6d446ac962442f518a9bbbda0c915425d6cd15f166259dead8d37050e12072']],
  ['7f6af4cafcff2aaf', ['8da4aedff67f4f2810dec817ca07e1e1d9f6af64e5220acd7f7caab773f809f9', 'd3c3727cada7af1357ab6c5ec2fa96a255922cffd7e1028a554a94e6d50c8e00']],
  ['83f21cfa63eab18f', ['4d1696d4a42811acc81ae83cb4a3a8e53e2c4f6ac3830447c9ef99030ec634dd', '73e8c022868662f3a9375c8ea1a4f4eb8f7ca84e24e4474d7f18d658de4bde87']],
  ['8c6a0abab760b1dc', ['632570cc3f628ec25a5782eb816c138c87575a03b7d722ad01d9f91710846cf3', '094ca73557676a4bcae45d7f5dcbacb69a911786e58259fdb72deaf2128ec076']],
  ['98d86c7c8da22e52', ['a08a036fbc1434f3c0bfec44d64c2d9adb2bd55fc67b62825571d164319ac622', '899efca54699221fce2029141cb3ce277a56285aa1bc5a1995e387cd705dc56d']],
  ['a2b79c7df4dc31e7', ['2bd0140883eb6f5b7b5c570222b77407f846ced4dcf2cdfd97a99967329e6acf', '48dd653ccb1d2a45e1daa1eeedc0da8d0aab788f3a26c4201f2d1d4b93ad7469']],
  ['b4130175dc0a855e', ['ea371eb5ef5439338a098c72b37dba4ea41f933d30358c0674bef0e64e5164ea', 'a77ecb4e4ef1af1518969505a5b91d6831b68d3dfabd6f6def604a92a905ad72']],
  ['b5b4289ee7ca4222', ['56f2f3527da77b8c68611c806b367d996dd418f40b397a059c69e8e628922abe', 'e3e8095e6ed79e5e25d19c1cdc9397dfe8088f818df179f2155f2d108861b84d']],
  ['e229880f6ad33d6f', ['cbb558faeeb95def389eb2d4d5559299293e5edeac6aa1f405be29b291fe69a5', '756ae386d8a66b217157584ace3c7394f3c1021101dd8a6d95e8e5c19cb84d43']],
  ['e69a67d8a3d7b7a9', ['efe1e02cb253ef151624ca0a77a975f8efefcb66292bb7dc423954f577887687', '5989384cb040b1419a3d2235ba84549e3a15030fe10bd56bcea58b001e8d26ef']],
  ['e8776198aafad33e', ['f44c5a644952bc42c4e121614abe81e062557bf967714e2e27e932229e0a0c37', '6aa904b0c72a2e6007125d54e93bf4446fc177989dd0e5a1161e91be29a2d9b7']],
  ['eb4b0810d476bc5e', ['2af3ae51ba944565eaa9abdf46049d53784d13f8a23aef5c466489634a086459', '954c0cceb2a60c4beca5a75c30c0f2dd459c4f467aaf02e11b5a735c63441fc4']],
]);
// qinglong-authcheck-pins: end

function hasAccount(value) {
  return value && typeof value === 'object' && !Array.isArray(value)
    && ['id', 'uid', 'userId', 'user_id', 'memberId', 'nickname', 'nickName', 'username', 'mobile']
      .some(key => (typeof value[key] === 'string' && value[key].trim()) || (Number.isSafeInteger(value[key]) && value[key] > 0));
}

function pipixCookie(value) {
  const session = value.split(';').map(field => field.trim()).find(field => /^sessionid=/i.test(field));
  return session ? 'sessionid=' + session.slice(session.indexOf('=') + 1) : 'sessionid=' + value;
}

const DIRECT = new Map([
  ['GYJ_TOKEN', ['https://member.guoyuejiu.com/api/user/info', 'Authorization',
    reply => String(reply.code) === '0' && (hasAccount(reply.data) ||
      (reply.data !== null && /^\d+(?:\.\d+)?$/.test(String(reply.data?.score)))), value => value,
    {Referer: 'https://servicewechat.com/wxeff120e4d11594c0/72/page-frame.html'}]],
  ['PPX_COOKIE', ['https://api.pipix.com/bds/user/user_profile/', 'Cookie',
    reply => reply.status_code === 0 && hasAccount(reply.data?.user), pipixCookie]],
]);

const HELD = new Map([
  ['HGF_COOKIE', '原检查会提交签到，独立的本人状态只读接口待核验'],
  ['HLZJ_UNID', '原 UnionID 必须先创建游戏会话，现有配置无可核验的纯读授权'],
  ['LAOBAN_OPENID', '旧商城域的 TLS 和客户端正常授权仍待核验'],
  ['XPFARM_TOKEN', '旧服务域无法解析，官方替代入口待核验'],
]);

function safeCredential(service, credential) {
  if (typeof credential !== 'string' || !credential.trim() || /[\r\n\x00-\x1f\x7f]/.test(credential)) return false;
  if (['MOTO_TOKEN', 'SHUI_FEI_COOKIE'].includes(service)) {
    if (!/^.+#.+$/.test(credential) || (service === 'MOTO_TOKEN' && !/^[^#]+#\d+$/.test(credential))) return false;
  }
  if (service === 'PPX_COOKIE' && !/^[^=;\s]+$/.test(credential) &&
      !credential.split(';').some(field => /^sessionid=[^=;\s]+$/i.test(field.trim()))) return false;
  if (service === 'TEBU_JSON') {
    let fields;
    try { fields = JSON.parse(credential); } catch { return false; }
    return fields && typeof fields === 'object' && !Array.isArray(fields) && Object.keys(fields).length > 0
      && Object.entries(fields).every(([key, value]) => /^[a-z0-9-]+$/i.test(key) && typeof value === 'string'
        && !/[\r\n\x00-\x1f\x7f]/.test(value));
  }
  return true;
}

function rawAccounts(env) {
  const rows = new Map();
  const nativeKeys = new Set();
  let invalid = 0;
  let duplicates = 0;
  const add = (service, credential) => {
    if (!LEGACY_SERVICES.has(service) || !safeCredential(service, credential)) {
      invalid++;
      return;
    }
    if (!rows.has(service)) rows.set(service, new Set());
    const values = rows.get(service);
    const value = credential.trim();
    let nativeKey = '';
    if (service === 'MOTO_TOKEN') nativeKey = JSON.stringify([service, value.split('#').at(-1)]);
    if (service === 'MAWUW_TOKEN') nativeKey = JSON.stringify([service, value.split('#', 1)[0]]);
    if (service === 'TEBU_JSON') {
      const fields = Object.fromEntries(Object.entries(JSON.parse(value)).map(([name, input]) => [name.toLowerCase(), input]));
      if (fields['ezr-cop-id'] && fields['ezr-vuid']) nativeKey = JSON.stringify([service, fields['ezr-cop-id'], fields['ezr-vuid']]);
    }
    if (values.has(value) || (nativeKey && nativeKeys.has(nativeKey))) {
      duplicates++;
      return;
    }
    if (nativeKey) nativeKeys.add(nativeKey);
    values.add(value);
  };
  if (env.AUTH_CHECK_ACCOUNTS) {
    for (const line of env.AUTH_CHECK_ACCOUNTS.split(/\r?\n/).filter(value => value.trim())) {
      try {
        const record = JSON.parse(line);
        add(record.service, record.credential);
      } catch { invalid++; }
    }
  } else {
    for (const service of LEGACY_SERVICES.keys()) {
      const canonical = {AMX_TOKEN: 'AMX_LEGACY_TOKEN', LONG_FOR_TOKEN: 'LONGHU_RYH_TOKEN'}[service];
      const input = (canonical && env[canonical] !== undefined ? env[canonical] : env[service]) || '';
      for (const credential of input.split(/\r?\n/).filter(value => value.trim())) add(service, credential);
    }
  }
  return {rows, invalid, duplicates};
}

function pinnedCall(file, catalog, use) {
  const source = path.join(__dirname, file);
  let bytes;
  try {
    const info = statSync(source);
    if (!info.isFile() || info.size > 2_097_152) return {valid: false, reason: '规范脚本文件无效'};
    bytes = readFileSync(source);
  } catch {
    return {valid: false, reason: '规范任务脚本不在青龙脚本目录中'};
  }
  const digest = createHash('sha256').update(bytes).digest('hex');
  if (!READ_ONLY_SHA256.get(catalog)?.includes(digest)) {
    return {valid: false, reason: '规范脚本未部署已核验的只读版本，请检查青龙脚本版本'};
  }
  const temp = mkdtempSync(path.join(tmpdir(), 'qinglong-auth-'));
  return (async () => {
    try {
      const copy = path.join(temp, file);
      writeFileSync(copy, bytes, {mode: 0o600, flag: 'wx'});
      return await use(copy);
    } finally {
      rmSync(temp, {recursive: true, force: true});
    }
  })();
}

function appCheck(service, credentials, options) {
  const [file, catalog, mode = '--auth-check', credentialKey = service] = options;
  const env = Object.fromEntries(['PATH', 'LANG', 'LANGUAGE', 'LC_ALL', 'LC_CTYPE', 'TZ', 'NODE_PATH']
    .filter(name => process.env[name] !== undefined).map(name => [name, process.env[name]]));
  env[credentialKey] = credentials.join('\n');
  if (service === 'LONG_FOR_TOKEN' && process.env.LONGHU_RYH_CLIENT_KEY !== undefined) {
    env.LONGHU_RYH_CLIENT_KEY = process.env.LONGHU_RYH_CLIENT_KEY;
  }
  env.QINGLONG_NOTIFY = '0';
  env.QINGLONG_NOTIFY_SCRIPTS = '';
  const interpreter = file.endsWith('.py') ? 'python3' : process.execPath;
  return pinnedCall(file, catalog, script => new Promise(resolve => execFile(interpreter, [script, mode],
    {timeout: Math.min(180_000, 25_000 * credentials.length), maxBuffer: 2_097_152, killSignal: 'SIGKILL', env},
    (_error, stdout) => {
      const lines = stdout.split(/\r?\n/).filter(row => row.startsWith('TASK_SUMMARY='));
      if (lines.length !== 1) return resolve({valid: false, reason: '规范任务未返回唯一检查汇总'});
      let summary;
      try { summary = JSON.parse(lines[0].slice('TASK_SUMMARY='.length)); }
      catch { return resolve({valid: false, reason: '规范任务汇总格式无效'}); }
      if (summary.catalogId !== catalog || summary.mode !== 'live' || !Array.isArray(summary.results)) {
        return resolve({valid: false, reason: '规范任务汇总无法绑定到本次只读检查'});
      }
      const states = summary.results.map(row => row.status === 'success' && row.ok === true ? 'success'
        : row.status === 'skipped' ? 'skipped' : 'failed');
      const checks = service === 'TIE_BA_COOKIE' ? summary.results.map(row => row.checks) : undefined;
      resolve({valid: true, states, checks});
    })));
}

async function directCheck(service, credentials, request) {
  const [url, header, confirm, normalize = value => value, extraHeaders = {}] = DIRECT.get(service);
  const states = [];
  const reasons = [];
  let stopped = false;
  for (const credential of credentials) {
    if (stopped) {
      states.push('skipped');
      reasons.push('该站点已要求验证或暂缓请求');
      continue;
    }
    try {
      const reply = await request(url, {headers: {...extraHeaders, [header]: normalize(credential), Accept: 'application/json'}});
      if ([403, 412, 418, 429].includes(Number(reply.code ?? reply.status_code))) {
        throw new CheckinError('服务要求验证或暂缓请求', true);
      }
      const confirmed = confirm(reply);
      states.push(confirmed ? 'success' : 'failed');
      reasons.push(confirmed ? '' : '业务回执无法确认本人会话');
    } catch (error) {
      stopped = Boolean(error.stop);
      states.push('failed');
      reasons.push(stopped ? '服务要求官方验证、限流或暂缓请求' : '请求未完成或回执无法解析');
    }
  }
  return {valid: true, states, reasons};
}

async function main(env = process.env, deps = {}) {
  const started = Date.now();
  const startedAt = new Date(started).toISOString();
  const dry = env.AUTH_CHECK_DRY_RUN === '1';
  const enabled = env.ENABLE_CHECK_TOKEN === 'true';
  const {rows, invalid, duplicates} = rawAccounts(env);
  const total = [...rows.values()].reduce((sum, credentials) => sum + credentials.size, 0);
  const configurationError = Boolean(invalid || !total || (!dry && !enabled));
  const accountCheck = deps.appCheck || appCheck;
  const footerSource = deps.footer || qinglongRandomText;
  const sender = deps.notice || sendCheckinSummary;
  log(`🚀 ${AUTH_TITLE} | 开始时间 ${startedAt} | ${dry ? '断网预演' : '只读检查'} | ${total} 个账号`);
  log(`🔄 阶段 1 · 配置核验 | ${rows.size} 项服务 | ${duplicates} 个重复账号配置`);
  if (invalid) log(`❌ ${invalid} 行账号配置无效，继续检查有效项`);
  if (!total || (!dry && !enabled)) log('❌ 请提供账号配置并将 ENABLE_CHECK_TOKEN 设为 true');
  const history = [];
  const accountStatistics = {total, success: 0, failed: 0, skipped: 0, partial: 0, preview: 0};
  if (dry || enabled) for (const [service, accounts] of rows) {
    const title = LEGACY_SERVICES.get(service);
    const heldReason = HELD.get(service);
    const begin = Date.now();
    log(`🔄 阶段 2 · 账号检查 | ${title} | ${accounts.size} 个`);
    let result;
    const binding = VERIFIED.get(service);
    if (!dry && !heldReason && binding) {
      try { result = await accountCheck(service, [...accounts], binding); }
      catch { result = {reason: '规范任务运行失败，详情已隐藏'}; }
    } else if (!dry && !heldReason && DIRECT.has(service)) {
      result = await directCheck(service, [...accounts], deps.request || requestJson);
    }
    for (let index = 0; index < accounts.size; index++) {
      const accountStart = history.length;
      const profile = result?.checks?.[index];
      const steps = service === 'TIE_BA_COOKIE' ? [['贴吧登录状态', profile?.login], ['贴吧成长账号', profile?.growth]]
        : [[title, result?.states?.[index]]];
      for (const [task, outcome] of steps) {
        const status = heldReason ? 'skipped' : dry ? 'dry-run' : ['success', 'failed', 'skipped'].includes(outcome) ? outcome : 'skipped';
        const message = heldReason ? `未迁移：${heldReason}` : dry ? 'DRY_RUN_OK 断网参数已检查'
          : status === 'success' ? '本人会话已核验' : status === 'failed'
          ? result?.reasons?.[index] || '业务回执无法确认本人会话'
          : result?.reasons?.[index] || result?.reason || '前置凭据不足或服务停止，检查未执行';
        const durationMs = Date.now() - begin;
        history.push({service, task, account: index + 1, status, durationMs, message});
        log(`${ICON[status]} ${task} 账号 ${index + 1} | ${message} | ${durationMs}ms`);
      }
      const outcomes = history.slice(accountStart).map(row => row.status);
      const states = new Set(outcomes);
      const accountState = dry && !heldReason ? 'preview' : states.size > 1 ? 'partial' : outcomes[0];
      accountStatistics[accountState]++;
      log(`📊 ${title} 账号 ${index + 1} | 任务 ${outcomes.length} | 成功 ${outcomes.filter(state => state === 'success').length} | 失败 ${outcomes.filter(state => state === 'failed').length} | 跳过 ${outcomes.filter(state => state === 'skipped').length}`);
    }
  }
  const success = history.filter(row => row.status === 'success').length;
  const skipped = history.filter(row => row.status === 'skipped').length;
  const failed = history.filter(row => row.status === 'failed').length;
  const status = configurationError ? 'configuration-error' : dry ? 'dry-run' : failed || skipped
    ? success ? 'partial-failure' : 'failure' : 'success';
  const preview = history.filter(row => row.status === 'dry-run').length;
  const accountSummary = `账号统计 ${total} 个 | 成功 ${accountStatistics.success} | 失败 ${accountStatistics.failed} | 部分完成 ${accountStatistics.partial} | 跳过 ${accountStatistics.skipped} | 预演 ${accountStatistics.preview}`;
  const taskSummary = `任务统计 ${history.length} 项 | 成功 ${success} | 失败 ${failed} | 跳过 ${skipped} | 预演 ${preview} | 重复配置 ${duplicates}`;
  const notes = history.map(row => `${row.task} 账号 ${row.account}，${row.message}`);
  const {text: footer} = await footerSource({dryRun: dry || configurationError, timeoutMs: 3000});
  let notification = 'failed';
  try { notification = await sender(AUTH_TITLE, [...notes, accountSummary, taskSummary, footer].join('\n'), dry,
    ['AUTH_CHECK_ACCOUNTS', 'AMX_LEGACY_TOKEN', 'LONGHU_RYH_TOKEN', 'LONGHU_RYH_CLIENT_KEY', ...LEGACY_SERVICES.keys()]); } catch { log('⚠️ 通知模块运行失败'); }
  const durationMs = Date.now() - started;
  const finishedAt = new Date().toISOString();
  log('📋 阶段 3 · 任务与账号汇总');
  log(accountSummary);
  log(taskSummary);
  log(`🏁 完成时间 ${finishedAt} | 耗时 ${durationMs}ms | 最终状态 ${status} | 通知 ${notification}`);
  console.log('TASK_SUMMARY=' + JSON.stringify({status, mode: dry ? 'dry-run' : 'live', accounts: total, tasks: history.length,
    success, failed, skipped, duplicates, configurationError, notification, startedAt, finishedAt, durationMs,
    accountStatistics, taskStatistics: {total: history.length, success, failed, skipped, preview}, results: history}));
  console.log(footer);
  return configurationError || failed || (!dry && skipped) ? 1 : 0;
}

if (require.main === module) {
  main().then(code => { process.exitCode = code; });
}

module.exports = {main, VERIFIED, DIRECT};
