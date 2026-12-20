<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZeroTier Plus · Koolcenter</title>
<link rel="stylesheet" href="/index_style.css">
<link rel="stylesheet" href="/form_style.css">
<link rel="stylesheet" href="/css/element.css">
<link rel="stylesheet" href="/res/softcenter.css">
<script src="/js/jquery.js"></script><script src="/state.js"></script><script src="/general.js"></script><script src="/popup.js"></script><script src="/help.js"></script><script src="/validator.js"></script><script src="/res/softcenter.js"></script>
<style>
#ztplus{--panel:#26353e;--line:#41515c;--muted:#b9c8d2;--accent:#65d5d0;width:100%;max-width:100%;margin:16px auto;padding:16px;color:#eef5f8;background:#19262f;border:1px solid var(--line);border-radius:12px;font:14px/1.65 system-ui,"Microsoft YaHei",sans-serif;box-sizing:border-box}
#ztplus *{box-sizing:border-box}#ztplus h1{font-size:25px;letter-spacing:.3px;margin:0}#ztplus h2{font-size:17px;margin:0 0 12px}#ztplus h3{font-size:15px;margin:0 0 10px}#ztplus p{margin:7px 0 14px}#ztplus .muted,#ztplus small{color:var(--muted)}#ztplus .head,#ztplus .row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}#ztplus .head{justify-content:space-between;margin-bottom:16px}#ztplus .badge{font-size:12px;color:var(--accent);border:1px solid #397571;border-radius:20px;padding:2px 10px}#ztplus .tabs{display:flex;gap:6px;border-bottom:1px solid var(--line);padding-bottom:12px;margin:16px 0;flex-wrap:wrap}
#ztplus button,#ztplus #ztpBack,#ztplus input,#ztplus select{font:inherit;border-radius:6px;border:1px solid #5b6e7b;padding:7px 12px;min-height:38px;color:#f4f8fa;background:#31444f;max-width:100%}#ztplus #ztpBack{text-decoration:none}#ztplus button{cursor:pointer}#ztplus button:hover:not(:disabled),#ztplus #ztpBack:hover{border-color:var(--accent);background:#3b5660}#ztplus button:focus-visible,#ztplus #ztpBack:focus-visible,#ztplus input:focus-visible,#ztplus select:focus-visible{outline:2px solid var(--accent);outline-offset:2px}#ztplus button:disabled{opacity:.45;cursor:not-allowed}#ztplus .primary,#ztplus [aria-selected="true"]{background:#246666;border-color:var(--accent)}#ztplus .danger{border-color:#b4776e;color:#ffcbc3}#ztplus input{background:#17262e;min-width:0}#ztplus input[type=file]{width:100%;font-size:13px}#ztplus label{display:block;color:var(--muted);margin-bottom:5px}#ztplus .grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}#ztplus .card{padding:16px;border:1px solid var(--line);border-radius:8px;background:var(--panel);margin-bottom:12px}#ztplus .stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}#ztplus .stat{padding:10px;background:#1d2b34;border-radius:6px;overflow-wrap:anywhere}#ztplus .stat strong{display:block;font-size:17px;color:var(--accent)}#ztplus .notice{background:#34352b;color:#ffe0a3;border-left:3px solid #e0b65f;padding:10px 12px;white-space:pre-line}#ztplus .result{padding:11px 12px;background:#13232b;border-radius:6px;overflow-wrap:anywhere;white-space:pre-wrap}#ztplus .table-wrap{overflow-x:auto}#ztplus table{border-collapse:collapse;width:100%;font-size:13px}#ztplus th,#ztplus td{text-align:left;border-bottom:1px solid var(--line);padding:9px 7px;overflow-wrap:anywhere}#ztplus th{color:var(--muted);font-weight:500}#ztplus td button{font-size:12px;padding:3px 9px}#ztplus .foot{border-top:1px solid var(--line);padding-top:12px;font-size:12px;color:var(--muted)}#ztplus [hidden]{display:none!important}
@media(max-width:700px){#ztplus{margin:10px auto;padding:12px;width:100%}#ztplus .grid{grid-template-columns:1fr}#ztplus .stats{grid-template-columns:repeat(2,minmax(0,1fr))}#ztplus .tabs button{flex:1 1 40%}#ztplus .row input{flex:1;width:100%}#ztplus h1{font-size:22px}#ztplus .stat strong{font-size:15px}#ztplus .stat:nth-child(3),#ztplus .stat:nth-child(4){grid-column:1/-1}#ztplus #peers td{white-space:nowrap;padding:8px 4px;font-size:12px}}
#ztpLayout{table-layout:fixed;width:998px;max-width:100%;margin:auto;border-spacing:0}
#ztpLayout>tbody>tr>td{vertical-align:top;padding:0}
#ztpLayout .zt-side{width:202px}#ztpLayout .zt-pad{width:17px}#ztpLayout .zt-end{width:10px}
#ztpLayout .zt-body{min-width:0}#ztpLayout #app{margin-right:6px}
#ztplus .tabs button{padding:7px 11px}#ztplus .grid>*{min-width:0}
#ztplus .subnote{font-size:13px;color:var(--muted);white-space:pre-line;overflow-wrap:anywhere}
#ztplus .mono td{font:13px/1.5 ui-monospace,Consolas,monospace;vertical-align:top}
#ztplus .mono th{white-space:nowrap}#ztplus .mono td:nth-child(1){white-space:nowrap}
#ztplus .mono td:last-child{overflow-wrap:anywhere;min-width:108px}#ztplus .mono td:nth-child(5){min-width:102px}
#ztplus #peers td:nth-child(4){text-align:right}#ztplus #peers td:nth-child(5){color:var(--accent)}
#ztplus .table-wrap{max-width:100%}#ztplus .routes td{font:13px/1.5 ui-monospace,Consolas,monospace;white-space:nowrap}
#ztplus .routes th{white-space:nowrap}#ztplus .routes tr:hover,#ztplus .mono tr:hover{background:#31444f}
#ztplus .routes td:first-child{color:var(--accent)}#ztplus .routes tr.sameTarget td:first-child{color:#ffe0a3}
#ztplus .routes tr.sameTarget td:first-child:before{content:"同目标 ";font-size:11px}
#ztplus .routes td.subnote{white-space:normal;color:var(--muted)}#ztplus .explain{margin:14px 0;color:var(--muted)}
#ztplus .explain dt{font-weight:bold;color:#eef5f8}#ztplus .explain dd{margin:0 0 8px}
#ztpMenuToggle{display:none}
@media(max-width:1015px){
  /* Keep ASUS's fixed-width banner scrollable without widening the plugin. */
  #TopBanner,#footer{position:relative;max-width:100%;overflow-x:auto}
  #ztpLayout,#ztpLayout>tbody,#ztpLayout>tbody>tr,#ztpLayout>tbody>tr>.zt-body,#ztpLayout>tbody>tr>.zt-side{display:block;width:100%;box-sizing:border-box}
  #ztpLayout .zt-pad,#ztpLayout .zt-end{display:none}#ztpLayout #app{margin:0}
  #ztpLayout .zt-side,#ztpLayout #tabMenu{overflow-x:auto}#ztpLayout .zt-side{margin-bottom:6px}
  #ztpMenuToggle{display:block;background:#31444f;color:#fff;padding:8px 12px;border:1px solid #5b6e7b;border-radius:4px}
  #ztpMenuToggle[aria-expanded="false"]+div{display:none}
}
</style>
</head>
<body class="bg" onload="ZT.init()">
<div id="TopBanner"></div>
<div id="Loading" class="popup_bg"></div>
<table id="ztpLayout" class="content" align="center" cellpadding="0" cellspacing="0" role="presentation">
<tr><td class="zt-pad"></td><td class="zt-side">
<button id="ztpMenuToggle" aria-expanded="false" aria-controls="ztpMenu">华硕导航 ▾</button>
<div id="ztpMenu"><div id="mainMenu"></div><div id="subMenu"></div></div>
</td><td class="zt-body">
<div id="tabMenu" class="submenuBlock"></div>
<div id="app" skin="ASUSWRT">
<main id="ztplus">
<header class="head">
  <div><div class="muted">KOOLCENTER · ASUS HND / RT-AC86U</div><h1>ZeroTier Plus <span class="badge">v0.1.3</span></h1></div>
  <div class="row"><a id="ztpBack" href="/Module_Softcenter.asp">← 返回软件中心</a><button id="refresh">刷新状态</button></div>
</header>
<div id="result" class="result" role="status" aria-live="polite">正在读取状态…</div><p id="freshness" class="muted"></p><p id="warnings" class="notice" hidden></p>
<nav class="tabs" role="tablist" aria-label="管理分组"><button id="tab-overview" role="tab" aria-controls="overview" aria-selected="true">运行概览</button><button id="tab-network" role="tab" aria-controls="network" aria-selected="false">网络与 LAN</button><button id="tab-routes" role="tab" aria-controls="routes" aria-selected="false">路由表</button><button id="tab-advanced" role="tab" aria-controls="advanced" aria-selected="false">Moon / Planet</button><button id="tab-maintenance" role="tab" aria-controls="maintenance" aria-selected="false">迁移与维护</button></nav>
<section id="overview" role="tabpanel" aria-labelledby="tab-overview">
<div class="card"><h2>服务状态</h2><div id="stats" class="stats"></div><p id="details" class="muted"></p><div class="row"><button id="start" class="primary">启动</button><button id="stop" class="danger">停止</button><button id="restart">重启</button></div></div>
<div class="grid"><div class="card"><h3>开机启动</h3><p id="bootState"></p><div class="row"><button id="bootOn">启用</button><button id="bootOff">关闭</button></div></div><div class="card"><h3>异常退出恢复</h3><p id="guardState"></p><p class="muted">仅在进程退出时重试。15 分钟最多 3 次，不因丢包或离线重启。</p><div class="row"><button id="guardOn">启用守护</button><button id="guardOff">关闭守护</button><button id="resetguard">解除熔断</button></div></div></div>
<div class="card"><h2>对等节点</h2>
<p class="subnote">公网 IP 来自可见的活跃路径，不一定是当前使用的地址。直连地址为首选物理 IP 和端口，不是 ZeroTier 虚拟 IP。共用公网出口时请以节点 ID 区分。</p>
<div class="table-wrap"><table class="mono"><thead><tr><th>节点 ID</th><th>角色</th><th>链路</th><th>延迟 ms</th><th>公网 IP</th><th>当前直连地址</th></tr></thead><tbody id="peers"></tbody></table></div></div>
</section>
<section id="network" role="tabpanel" aria-labelledby="tab-network" hidden>
<div class="card"><h2>加入网络</h2><label for="networkId">网络 ID · 16 位十六进制</label><div class="row"><input id="networkId" maxlength="16" placeholder="例如 8056c2e21c000001" autocomplete="off" spellcheck="false"><button id="join" class="primary">加入网络</button></div><p class="muted">需要服务运行且本地 API 可用。加入后，请在网络控制器中授权此节点。</p><div class="table-wrap"><table><thead><tr><th>网络 ID / 名称</th><th>状态</th><th>接口</th><th>分配地址</th><th>操作</th></tr></thead><tbody id="networks"></tbody></table></div></div>
<div class="card"><h2>访问路由器 LAN</h2><p class="notice">仅支持 IPv4，只将一个明确指定的 ZeroTier 网络接入本路由器 LAN。请仅信任你管理的网络及其成员；启用后这些成员可能访问内网设备。</p><p id="lanState"></p><div class="grid"><div><label for="lanMode">转发模式</label><select id="lanMode"><option value="off">关闭 LAN 转发</option><option value="route">路由模式（保留源地址）</option><option value="nat">NAT 模式（地址转换）</option></select></div><div><label for="lanNetwork">唯一目标网络 · 16 位 ID</label><input id="lanNetwork" maxlength="16" autocomplete="off" spellcheck="false"></div></div>
<dl class="explain">
<dt>关闭</dt><dd>只撤销 Plus 的转发和 NAT 规则，不阻断固件原本允许的访问。</dd>
<dt>路由模式</dt><dd>保留远端设备的 ZeroTier 源 IP。LAN 设备的回程路由需经过本路由器，适合它就是默认网关的情况。</dd>
<dt>NAT 模式</dt><dd>把源 IP 转换为本路由器的 LAN 地址。无法配置回程路由时使用，内网设备看不到远端原始 IP。</dd>
</dl>
<p class="muted">两种模式都需要远端有通往 LAN 的路由（通常由控制器下发）。Active Bridge 是二层桥接授权，不会自动连接 br0，也不是三层转发的前提。</p>
<p id="bridgeState" class="subnote"></p><button id="lanApply">应用 LAN 设置</button></div>
</section>
<section id="routes" role="tabpanel" aria-labelledby="tab-routes" hidden>
<p class="subnote" id="routeNote"></p>
<div class="card"><h2>ZeroTier 管理路由</h2>
<p class="subnote">控制器下发的目标和下一跳不一定写入本机路由表。下一跳为本机时，通常是给其他成员使用的路由。</p>
<div class="table-wrap"><table class="routes"><thead><tr><th>目标网段</th><th>下一跳</th><th>所属网络 / 接口</th><th>Metric</th></tr></thead><tbody id="managedRoutes"></tbody></table></div></div>
<p class="subnote">主路由表中，同目标的多条记录用黄色标出。相同前缀下通常优先使用较低的 Metric，实际选路还受策略路由影响。未提供的字段记为 —。</p>
<div class="card"><h2>路由器主路由表 · IPv4</h2>
<div class="table-wrap"><table class="routes"><thead><tr><th>目标</th><th>下一跳</th><th>接口</th><th>Metric</th><th>类型 / 协议</th></tr></thead><tbody id="kernel4"></tbody></table></div></div>
<div class="card"><h2>路由器主路由表 · IPv6</h2>
<div class="table-wrap"><table class="routes"><thead><tr><th>目标</th><th>下一跳</th><th>接口</th><th>Metric</th><th>类型 / 协议</th></tr></thead><tbody id="kernel6"></tbody></table></div></div>
</section>
<section id="advanced" role="tabpanel" aria-labelledby="tab-advanced" hidden>
<div class="card"><h2>Moon 根节点</h2><div class="grid"><div><label for="worldId">World ID（16 位）或根节点 ID（10 位）</label><input id="worldId" maxlength="16" autocomplete="off" spellcheck="false"></div><div><label for="rootId">根节点 ID（10 位，可单独指定）</label><input id="rootId" maxlength="10" autocomplete="off" spellcheck="false"></div></div><p class="muted">只填写 10 位根节点 ID 时，会在左侧补零生成 16 位 World ID。R2 接受前 6 位为零的 World ID，种子节点可单独指定。</p><button id="orbit">连接 Moon</button><div class="table-wrap"><table><thead><tr><th>World ID</th><th>链路</th><th>操作</th></tr></thead><tbody id="moons"></tbody></table></div></div>
<div class="grid"><div class="card"><h3>替换 Planet</h3><p id="planetState"></p><label for="planetFile">Planet 二进制文件 · 1–8480 字节</label><input id="planetFile" type="file"><p class="muted">先停止服务。仅导入可信文件，替换可能改变根节点信任及连接。</p><div class="row"><button id="planetUpload">上传并替换</button><button id="planetreset">恢复迁移时原始 Planet</button></div></div><div class="card"><h3>添加 Moon 文件</h3><label for="moonFile">Moon 二进制文件 · 1–8480 字节</label><input id="moonFile" type="file" accept=".moon"><p class="muted">先停止服务。文件将在路由器端校验；启动后手动刷新查看结果。</p><button id="moonUpload">上传并添加</button></div></div>
</section>
<section id="maintenance" role="tabpanel" aria-labelledby="tab-maintenance" hidden>
<div class="card"><h2>首次迁移</h2><p id="migrationState"></p><p class="muted">仅首次导入旧插件配置。请先停止服务，并停用旧插件，避免争用端口和身份。完成迁移后才能启动。</p><button id="migrate">首次导入</button></div>
<div class="card"><h2>本地私有快照</h2><p id="backupState"></p><p class="notice">仅保留一份路由器本地私有快照；新备份会覆盖旧快照。回滚会替换当前配置。备份与回滚均需停止服务。</p><div class="row"><button id="backup">创建 / 覆盖快照</button><button id="restore" class="danger">回滚到快照</button></div></div>
<div class="card"><h2>核心维护</h2><p>核心更新仅通过 SSH 进行。本页面不提供可执行文件上传，也不展示私钥或令牌。</p></div>
</section>
<p class="foot">所有操作均由路由器本地执行 · 页面按需刷新，无后台轮询 · 停止、重启、网络和根节点变更可能断开当前远程连接。</p>
</main></div>
</td><td class="zt-end"></td></tr></table>
<div id="footer"></div>
<script>
// The AC86U firmware calls this global from the asynchronous menuTree callback.
function menu_hook() {
  // ASUS uses the first visible tab as the destination of the software center sidebar item.
  if(typeof tabtitle!=='undefined'&&tabtitle.length)tabtitle[tabtitle.length-1]=['','软件中心','ZeroTier Plus'];
  if(typeof tablink!=='undefined'&&tablink.length)tablink[tablink.length-1]=['','Module_Softcenter.asp','Module_ztplus.asp'];
}
var ZT = (function () {
  'use strict';
  var state = null, busy = false, initialized = false, received = false, controls = [], tabs = ['overview','network','routes','advanced','maintenance'];
  var commands = {start:'start',stop:'stop',restart:'restart',bootOn:'boot:1',bootOff:'boot:0',guardOn:'guard:1',guardOff:'guard:0',resetguard:'resetguard',migrate:'migrate',backup:'backup',restore:'restore',planetreset:'planetreset'};
  var hex16 = /^[0-9a-f]{16}$/, hex10 = /^[0-9a-f]{10}$/;
  function el(id) { return document.getElementById(id); }
  function text(id,v) { el(id).textContent = String(v == null ? '—' : v); }
  function value(id) { return el(id).value.trim().toLowerCase(); }
  function message(s) { text('result',s); }
  function valid(c, internal) { return /^(status|start|stop|restart|resetguard|migrate|backup|restore|planetreset|boot:[01]|guard:[01]|lan:off)$/.test(c) || /^(join|leave|deorbit):[0-9a-f]{16}$/.test(c) || /^orbit:[0-9a-f]{16}:[0-9a-f]{10}$/.test(c) || /^lan:(route|nat):[0-9a-f]{16}$/.test(c) || (internal && /^(planet|moon):[0-9a-f]{8}$/.test(c)); }
  function allowed(c) {
    if(c === 'status') return true;
    if(!state) return false;
    var op=c.split(':')[0];
    if(op==='stop') return state.running || !!state.wanted;
    if(state.legacy && c!=='lan:off' && op!=='lan' && !/^(boot|guard):0$/.test(c)) return false;
    if(op==='migrate') return !state.migrated && !state.running;
    if(op==='restore') return state.backup && !state.running && !state.wanted;
    if(!state.migrated) return false;
    if(op==='start') return !state.running;
    if(op==='restart') return state.running;
    if(/^(backup|planet|moon|planetreset)$/.test(op) && (state.running || state.wanted)) return false;
    if(/^lan:(nat|route):/.test(c)) return state.running && state.api && !state.legacy;
    if(/^(join|leave|orbit|deorbit)$/.test(op)) return state.running && state.api;
    return true;
  }
  function sync() { controls.forEach(function(x){x.node.disabled = busy || !allowed(x.command);});el('refresh').disabled=busy; }
  function lock(v) { busy=v;sync(); }
  function fail(s) { state=null;lock(false);text('freshness','状态未知，请手动刷新后再操作。');message(s+'；操作结果可能未确认，请勿直接重复提交。'); }
  function request(url,body,done,upload) {
    var xhr=new XMLHttpRequest(), ended=false;
    function finish(error) { if(ended)return;ended=true;done(error,xhr); }
    try {
      xhr.open('POST',url,true);xhr.timeout=30000;
      if(!upload)xhr.setRequestHeader('Content-Type','application/x-www-form-urlencoded');
      xhr.onload=function(){finish(xhr.status>=200 && xhr.status<300 ? '' : '请求失败（HTTP '+xhr.status+'）');};
      xhr.onerror=function(){finish('连接失败');};xhr.ontimeout=function(){finish('请求超时');};xhr.onabort=function(){finish('请求已中断');};xhr.send(body);
    } catch(e) { finish('请求发送失败'); }
  }
  function statusValid(s) { return s && typeof s.running==='boolean' && typeof s.api==='boolean' && typeof s.migrated==='boolean' && typeof s.backup==='boolean' && Array.isArray(s.networks) && Array.isArray(s.peers) && Array.isArray(s.moons); }
  function parseResult(body) {
    var result;
    try { result=JSON.parse(body).result; }
    catch(error) {
      // Koolcenter 1.9.67 quotes the callback without escaping its JSON.
      var raw=/^\s*\{\s*"result"\s*:\s*"(\{[\s\S]*\})"\s*\}\s*$/.exec(body);
      if(!raw)throw error;
      result=raw[1];
    }
    return typeof result==='string'?JSON.parse(result):result;
  }
  function api(c) {
    request('/_api/',JSON.stringify({id:Math.floor(Math.random()*99999999)+1,method:'ztplus_config',params:[c],fields:''}),function(error,xhr){
      if(error){fail(error);return;}
      var r;
      try { r=parseResult(xhr.responseText);if(!r||typeof r.ok!=='boolean'||typeof r.message!=='string')throw Error();if(c==='status'&&r.ok&&!statusValid(r.data))throw Error(); }
      catch(e){fail('响应格式错误');return;}
      if(c==='status') {
        if(!r.ok){fail(r.message);return;}render(r.data);if(!received){message(r.message);received=true;}text('freshness','状态已刷新 · '+new Date().toLocaleTimeString('zh-CN',{hour12:false}));lock(false);return;
      }
      message(r.message);
      api('status');
    });
  }
  function refresh() { if(busy)return;lock(true);text('freshness','正在刷新…');api('status'); }
  function warning(c) {
    if(c.indexOf('lan:')===0)return '仅允许一个可信 ZeroTier 网络访问路由器 LAN（IPv4）。请确认信任该网络全部成员。变更可能断开连接，是否继续？';
    if(c==='backup')return '将覆盖唯一的本地私有快照，旧快照无法恢复。是否继续？';
    if(c==='restore')return '将用本地快照替换当前配置，可能断开后续连接。是否回滚？';
    return '即将执行 '+c+'。这可能改变服务或信任配置，并断开当前远程连接。请确保能从本地管理路由器，是否继续？';
  }
  function act(c) {
    if(busy)return;
    if(!valid(c,false)){message('命令或 ID 格式无效，请检查输入。');return;}
    if(!allowed(c)){message('当前状态不允许此操作，请检查迁移、服务、API 或快照状态。');return;}
    if(c==='status'){refresh();return;}
    if(!window.confirm(warning(c)))return;
    lock(true);message('正在执行，请稍候…');api(c);
  }
  function bind(id,command,fn) { var node=el(id);controls.push({node:node,command:command});node.addEventListener('click',fn||function(){act(command);}); }
  function row(parent,values,command,label) {
    var tr=document.createElement('tr');values.forEach(function(v){var td=document.createElement('td');td.textContent=String(v==null?'—':v);tr.appendChild(td);});
    if(command){var td=document.createElement('td'),b=document.createElement('button');b.textContent=label;b.addEventListener('click',function(){act(command);});controls.push({node:b,command:command,dynamic:true});td.appendChild(b);tr.appendChild(td);}
    el(parent).appendChild(tr);
    return tr;
  }
  function routeMessage(id,message,cols) {
    var cell=row(id,[message]).children[0];cell.colSpan=cols;cell.className='subnote';
  }
  function kernelTable(id,lines) {
    if(!Array.isArray(lines)||!lines.length){routeMessage(id,Array.isArray(lines)?'暂无记录':'无法读取主路由表',5);return;}
    var seen=Object.create(null);
    lines.forEach(function(line){
      var fields=line.trim().split(/\s+/);
      function field(key){var i=fields.indexOf(key);return i<0?null:fields[i+1];}
      var special=/^(blackhole|unreachable|prohibit|throw|broadcast|local|multicast|anycast|unicast|nat)$/;
      var type=special.test(fields[0])?fields.shift():null;
      var target=fields[0];
      if(!target||target==='nexthop'||fields.indexOf('nexthop')>=0||fields.indexOf('from')>=0){
        routeMessage(id,line,5);return;
      }
      var tr=row(id,[target,field('via'),field('dev'),field('metric'),type||field('proto')]);
      tr.title=line;
      if(seen[target])seen[target].className=tr.className='sameTarget';
      seen[target]=tr;
    });
  }
  function renderRoutes(s) {
    var bridges=[],count=0;
    s.networks.forEach(function(n){
      var name=(n.name||n.id)+' / '+(n.dev||'—');
      var permission=n.bridge===true?'已允许':n.bridge===false?'未允许':'未知';
      var member=n.inBr0===true?'已接入':n.inBr0===false?'未接入':'接入状态未知';
      bridges.push(name+' · Active Bridge：'+permission+' · br0：'+member);
      if(Array.isArray(n.routes))n.routes.forEach(function(r){
        var own=Array.isArray(n.ips)&&n.ips.some(function(ip){return ip.split('/')[0]===r.via;});
        row('managedRoutes',[r.target,r.via===null?'直连':r.via+(own?'（本机）':''),name,r.metric]);count++;
      });
    });
    text('bridgeState',bridges.join('\n')||'暂无网络桥接信息');
    if(!count)routeMessage('managedRoutes',s.api?'暂无记录':'本地 API 不可用',4);
    kernelTable('kernel4',s.routes4);kernelTable('kernel6',s.routes6);
    text('routeNote',s.routesTruncated?'路由记录过多，结果已截断。':'只读快照 · 点击「刷新状态」更新路由，不改变当前网络。');
  }
  function render(s) {
    state=s;controls=controls.filter(function(x){return !x.dynamic;});
    ['stats','networks','peers','moons','managedRoutes','kernel4','kernel6'].forEach(function(id){el(id).replaceChildren();});
    [['运行状态',s.running?'运行中':'已停止'],['连接状态',s.state],['节点 ID',s.node||'尚未分配'],['驻留内存',s.rss<0?'—':s.rss+' kB'],['承诺额度余量',s.commitFree===-1?'—':s.commitFree<0?'超出 '+(-s.commitFree)+' kB':s.commitFree+' kB'],['本地 API',s.api?'可用':'不可用']].forEach(function(a){var box=document.createElement('div'),label=document.createElement('span'),v=document.createElement('strong');box.className='stat';label.textContent=a[0];v.textContent=String(a[1]);box.appendChild(label);box.appendChild(v);el('stats').appendChild(box);});
    text('details','核心 '+s.core+' · 插件 '+s.version+' · PID '+s.pid);
    text('bootState',s.boot?'已启用开机启动':'开机启动已关闭');text('guardState',(s.guard?'异常退出恢复已启用':'异常退出恢复已关闭')+(s.tripped?' · 已熔断，请排查原因后解除':''));
    text('migrationState',s.migrated?'已完成迁移，不可再次导入。':'尚未迁移：请先完成首次导入。');text('backupState',s.backup?'已有本地快照，可回滚。':'尚无本地快照。');text('planetState','当前 Planet：'+s.planet);
    renderRoutes(s);
    var mode={off:'关闭',route:'路由模式',nat:'NAT 模式'};
    text('lanState','配置：'+(mode[s.lan]||'未知')+' · 网络：'+(s.lanNetwork||'未指定')+' · '+(s.lanActive?'Plus 已应用规则':'Plus 未应用规则'));el('lanMode').value=s.lan;el('lanNetwork').value=s.lanNetwork||'';
    var warnings=[];if(s.wanted&&!s.running)warnings.push('进程已退出。如需维护，先点击停止取消恢复任务。');if(s.legacy)warnings.push('旧插件已启用或正在运行，请先停用以避免冲突。');if(s.tripped)warnings.push('异常退出恢复已熔断，请排查原因后解除。');if(!s.migrated)warnings.push('请先在「迁移与维护」中导入原插件配置。');if(s.lan!=='off'&&!s.lanActive)warnings.push('LAN 转发已配置但未生效，请检查服务与目标网络。');text('warnings',warnings.join('\n'));el('warnings').hidden=!warnings.length;
    s.networks.forEach(function(n){row('networks',[n.id+' / '+n.name,n.status,n.dev,Array.isArray(n.ips)?n.ips.join(', '):'—'],hex16.test(n.id)?'leave:'+n.id:null,'离开');});
    s.peers.forEach(function(p){row('peers',[p.id,p.role,p.link,p.latency==null||p.latency<0?'—':p.latency,p.publicIp||'—',p.endpoint||'—']);});
    s.moons.forEach(function(m){row('moons',[m.id,m.link],hex16.test(m.id)?'deorbit:'+m.id:null,'移除');});
    [['networks',s.networks],['peers',s.peers],['moons',s.moons]].forEach(function(a){if(!a[1].length)row(a[0],['暂无记录']);});sync();
  }
  function join() { act('join:'+value('networkId')); }
  function orbit() { var w=value('worldId'),r=value('rootId');if(hex10.test(w)){if(!r)r=w;w='000000'+w;}if(!/^000000[0-9a-f]{10}$/.test(w)||!hex10.test(r)){message('请输入前 6 位为零的 World ID 和 10 位种子 ID，或仅填写 10 位根节点 ID。');return;}act('orbit:'+w+':'+r); }
  function lan() { var mode=el('lanMode').value;act(mode==='off'?'lan:off':'lan:'+mode+':'+value('lanNetwork')); }
  function upload(kind) {
    if(busy)return;
    if(!/^(planet|moon)$/.test(kind)||!allowed(kind)){message('请刷新状态并停止服务后上传。');return;}
    var file=el(kind+'File').files[0];if(!file||file.size<1||file.size>8480){message('请选择 1–8480 字节的二进制文件。');return;}
    if(!window.confirm('仅导入可信 '+kind+' 二进制文件。更改根节点可能断开连接，是否继续？'))return;
    var token='',i;for(i=0;i<8;i++)token+=Math.floor(Math.random()*16).toString(16);
    var name='ztplus-'+token+'.'+kind,form=new FormData();form.append(name,file,name);lock(true);message('正在上传并应用，请稍候…');
    request('/_upload',form,function(error){if(error){fail('上传失败：'+error);return;}el(kind+'File').value='';api(kind+':'+token);},true);
  }
  function tab(name) { if(tabs.indexOf(name)<0)return;tabs.forEach(function(t){el(t).hidden=t!==name;el('tab-'+t).setAttribute('aria-selected',String(t===name));}); }
  function init() {
    if(initialized)return;
    initialized=true;
    var toggle=el('ztpMenuToggle');
    toggle.addEventListener('click',function(){toggle.setAttribute('aria-expanded',String(toggle.getAttribute('aria-expanded')!=='true'));});
    if(typeof show_menu==='function') {
      try { show_menu(menu_hook); } catch(e) { console.warn('ASUS 菜单加载失败',e); }
    }
    Object.keys(commands).forEach(function(id){bind(id,commands[id]);});bind('join','join:',join);bind('orbit','orbit:',orbit);bind('lanApply','lan:',lan);bind('planetUpload','planet',function(){upload('planet');});bind('moonUpload','moon',function(){upload('moon');});
    el('refresh').addEventListener('click',refresh);tabs.forEach(function(t){el('tab-'+t).addEventListener('click',function(){tab(t);});});refresh();
  }
  return {init:init,act:act,refresh:refresh,render:render,join:join,orbit:orbit,lan:lan,upload:upload,tab:tab};
}());
</script>
</body>
</html>