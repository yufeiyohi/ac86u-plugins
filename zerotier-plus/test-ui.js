'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
function setup() {
  const html = fs.readFileSync(path.join(__dirname, 'webs/Module_ztplus.asp'), 'utf8');
  const nodes = {};
  class Element {
    constructor() { this.textContent = ''; this.value = ''; this.disabled = false; this.children = []; this.files = []; this.hidden = false; }
    appendChild(n) { this.children.push(n); return n; }
    replaceChildren() { this.children = []; }
    setAttribute(k,v) { this[k] = v; }
    addEventListener(k,f) { this['on'+k] = f; }
    set innerHTML(_) { throw Error('unsafe HTML'); }
  }
  for (const m of html.matchAll(/id="([^"]+)"/g)) nodes[m[1]] = new Element();
  const requests = [], confirmations = [];
  class XHR {
    open(method,url) { this.method=method; this.url=url; }
    setRequestHeader(k,v) { (this.headers ||= {})[k]=v; }
    send(body) { this.body=body; requests.push(this); }
    reply(result, status=200) { this.status=status; this.responseText=JSON.stringify({result}); this.onload(); }
  }
  const c = {document:{getElementById:id=>nodes[id],createElement:()=>new Element()}, XMLHttpRequest:XHR,
    FormData:class { constructor(){this.entries=[];} append(...a){this.entries.push(a);} },
    confirm:s=>{confirmations.push(s);return c.allowConfirm;}, allowConfirm:true,
    Math, JSON, Uint8Array, tabtitle:[''],tablink:[''],show_menu:()=>{c.menu=true;if(c.menu_hook)c.menu_hook();}, window:null};
  c.window=c;
  vm.createContext(c);
  for (const m of html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)) if(m[1].trim()) vm.runInContext(m[1],c);
  c.ZT.init();
  const state = {running:false,api:false,state:'OFFLINE',node:'',core:'1.14',version:fs.readFileSync(path.join(__dirname,'version'),'utf8').trim(),pid:0,rss:0,commitFree:100000,legacy:false,migrated:true,boot:false,guard:true,tripped:false,backup:true,lan:'off',lanNetwork:'',lanActive:false,planet:'原始',networks:[],peers:[],moons:[]};
  requests[0].reply(JSON.stringify({ok:true,message:'状态已更新',data:state}));
  return {c,nodes,requests,confirmations,state,html, set(p){Object.assign(state,p);c.ZT.render(state);}, last(){return requests.at(-1);}, command(){return JSON.parse(this.last().body).params[0];}};
}
test('ASUS shell, scoped offline UI and exact status API',()=>{
 const h=setup();
 for(const src of ['/js/jquery.js','/state.js','/general.js','/popup.js','/help.js','/validator.js','/res/softcenter.js','/index_style.css']) assert.ok(h.html.includes(src));
 for(const id of ['app','TopBanner','mainMenu','subMenu','tabMenu','footer']) assert.ok(h.nodes[id]);
 assert.match(h.html,/skin="ASUSWRT"/); assert.ok(h.c.menu); assert.ok(h.c.tablink[0].includes('Module_ztplus.asp'));
 const r=h.requests[0], b=JSON.parse(r.body);
 assert.equal(r.method,'POST');assert.equal(r.url,'/_api/');assert.equal(r.headers['Content-Type'],'application/x-www-form-urlencoded');
 assert.equal(b.method,'ztplus_config');assert.deepEqual(b.params,['status']);assert.equal(b.fields,'');assert.ok(Number.isInteger(b.id)&&b.id>0&&b.id<=99999999);
 assert.doesNotMatch(h.html,/https?:\/\/|setInterval|\.innerHTML\s*=/);
});
test('Koolcenter 1.9.67 wraps raw JSON in unescaped quotes; require a complete envelope',()=>{
 const h=setup();
 function send(body){const r=h.last();r.status=200;r.responseText=body;r.onload();}
 const wrap=x=>'{"result": "'+JSON.stringify(x)+'"}';
 h.c.ZT.refresh();const reply=wrap({ok:true,message:'状态已更新',data:{...h.state,migrated:false}});
 send(reply);assert.equal(h.nodes.migrate.disabled,false);assert.match(h.nodes.freshness.textContent,/已刷新/);
 h.c.ZT.act('migrate');assert.equal(h.command(),'migrate');send(wrap({ok:true,message:'收到 "数据"'}));
 assert.equal(h.nodes.result.textContent,'收到 "数据"');assert.equal(h.command(),'status');
 send(reply+'garbage');assert.equal(h.nodes.migrate.disabled,true);assert.match(h.nodes.result.textContent,/格式错误/);
});
test('mutations lock, confirm, refresh and preserve last action result',()=>{
 const h=setup();h.c.ZT.act('start');assert.equal(h.command(),'start');h.c.ZT.act('start');assert.equal(h.requests.length,2);
 h.last().reply({ok:true,message:'启动成功'});assert.equal(h.command(),'status');assert.equal(h.nodes.result.textContent,'启动成功');
 h.last().reply({ok:true,message:'刷新成功',data:h.state});assert.equal(h.nodes.result.textContent,'启动成功');
 h.c.allowConfirm=false;h.c.ZT.act('stop');assert.equal(h.requests.length,3);
});
test('gates enforce migration, stopped, running API and snapshot availability',()=>{
 const h=setup();h.set({migrated:false});h.c.ZT.act('start');assert.equal(h.requests.length,1);
 h.set({running:true,api:false,migrated:true});for(const cmd of ['migrate','backup','restore','planetreset','join:0123456789abcdef','orbit:0000001234567890:1234567890']) h.c.ZT.act(cmd);
 assert.equal(h.requests.length,1);h.set({running:false,backup:false});h.c.ZT.act('restore');h.c.ZT.act('migrate');assert.equal(h.requests.length,1);
});
test('network IDs, Moon shorthand, LAN trust and command whitelist',()=>{
 const h=setup();h.set({running:true,api:true});h.nodes.networkId.value='ABCDEF0123456789';h.c.ZT.join();assert.equal(h.command(),'join:abcdef0123456789');
 h.last().reply({ok:false,message:'拒绝'});assert.equal(h.command(),'status');h.last().reply({ok:true,message:'刷新',data:h.state});h.nodes.worldId.value='1234567890';h.nodes.rootId.value='';h.c.ZT.orbit();assert.equal(h.command(),'orbit:0000001234567890:1234567890');
 h.last().reply({ok:false,message:'拒绝'});assert.equal(h.command(),'status');h.last().reply({ok:true,message:'刷新',data:h.state});const n=h.requests.length;for(const cmd of ['join:bad','boot:2','start:foo','lan:nat:bad','stop;reboot','状态'])h.c.ZT.act(cmd);assert.equal(h.requests.length,n);
 h.nodes.lanMode.value='nat';h.nodes.lanNetwork.value='abcdef0123456789';h.c.ZT.lan();assert.equal(h.command(),'lan:nat:abcdef0123456789');assert.match(h.confirmations.at(-1),/信任/);assert.match(h.confirmations.at(-1),/断开/);
});
test('upload binary size, stopped gate, generated multipart field AND filename then token command',()=>{
 const h=setup();for(const size of [0,65536]){h.nodes.planetFile.files=[{size,name:'bad.planet'}];h.c.ZT.upload('planet');}assert.equal(h.requests.length,1);
 h.set({running:true});h.nodes.planetFile.files=[{size:16,name:'safe.planet'}];h.c.ZT.upload('planet');assert.equal(h.requests.length,1);h.set({running:false});
 h.c.ZT.upload('planet');const r=h.last();assert.equal(r.url,'/_upload');assert.equal(r.method,'POST');const a=r.body.entries[0];assert.match(a[0],/^ztplus-[0-9a-f]{8}\.planet$/);assert.equal(a[0],a[2]);assert.equal(r.headers,undefined);
 h.c.ZT.upload('moon');assert.equal(h.last(),r);r.reply({},200);assert.equal(h.command(),'planet:'+a[0].slice(7,15));
});
test('Moon upload and failed upload never apply token',()=>{
 const h=setup();h.nodes.moonFile.files=[{size:8480,name:'x.moon'}];h.c.ZT.upload('moon');assert.match(h.last().body.entries[0][0],/\.moon$/);h.last().reply({},500);assert.equal(h.requests.length,2);assert.match(h.nodes.result.textContent,/失败/);
});
test('transport, timeout, malformed responses release lock and invalidate stale status',()=>{
 for(const fail of [r=>r.onerror(),r=>r.ontimeout(),r=>r.reply({},503),r=>{r.status=200;r.responseText='bad';r.onload();},r=>r.reply({ok:true,message:'bad',data:{}})]) {
  const h=setup();h.c.ZT.refresh();fail(h.last());const n=h.requests.length;h.c.ZT.act('start');assert.equal(h.requests.length,n);h.c.ZT.refresh();assert.equal(h.requests.length,n+1);
 }
});
test('renders all status sections as text with hostile values and tab navigation',()=>{
 const h=setup(), evil='<img src=x onerror=alert(1)>';
 h.set({running:true,api:true,node:'1234567890',legacy:true,tripped:true,lan:'nat',lanNetwork:'abcdef0123456789',lanActive:false,networks:[{id:'abcdef0123456789',name:evil,status:'OK',dev:'zt0',ips:['10.0.0.1/24']}],peers:[{id:'1234567890',role:'LEAF',link:evil,latency:12}],moons:[{id:'0000001234567890',link:evil}]});
 assert.ok(h.nodes.networks.children.length);assert.ok(h.nodes.peers.children.length);assert.ok(h.nodes.moons.children.length);assert.match(h.nodes.warnings.textContent,/旧插件/);assert.match(h.nodes.warnings.textContent,/熔断/);
 h.c.ZT.tab('advanced');assert.equal(h.nodes.advanced.hidden,false);assert.equal(h.nodes.overview.hidden,true);
});
test('all permitted commands use the same API contract',()=>{
 for(const cmd of ['stop','restart','boot:1','boot:0','guard:1','guard:0','resetguard','backup','restore','planetreset','leave:abcdef0123456789','deorbit:0000001234567890','lan:off','lan:route:abcdef0123456789','orbit:0000001234567890:1234567890','migrate']) {
  const h=setup();h.set({running:/^(leave|deorbit|orbit|stop|restart|lan:route)/.test(cmd),api:true,migrated:cmd!=='migrate'});h.c.ZT.act(cmd);assert.equal(h.command(),cmd);
 }
});
test('initial load finishes visibly and rebuilt row buttons remain gated',()=>{
 const h=setup();assert.equal(h.nodes.result.textContent,'状态已更新');
 h.set({running:true,api:true,networks:[{id:'abcdef0123456789',name:'test',status:'OK',dev:'zt0',ips:[]}]});
 const button=h.nodes.networks.children[0].children.at(-1).children[0];assert.equal(button.disabled,false);
 button.onclick();assert.equal(h.command(),'leave:abcdef0123456789');assert.equal(button.disabled,true);
 h.last().reply({ok:true,message:'已离开'});h.last().reply({ok:true,message:'已刷新',data:{...h.state,running:false}});
 assert.equal(h.nodes.networks.children[0].children.at(-1).children[0].disabled,true);
});
test('cancel upload sends nothing; successful Moon upload applies exact token',()=>{
 const h=setup();h.nodes.moonFile.files=[{size:1,name:'moon'}];h.c.allowConfirm=false;h.c.ZT.upload('moon');assert.equal(h.requests.length,1);
 h.c.allowConfirm=true;h.c.ZT.upload('moon');const name=h.last().body.entries[0][0];h.last().reply({},204);assert.equal(h.command(),'moon:'+name.slice(7,15));
});
test('can cancel pending recovery when core is dead; no migration while legacy enabled',()=>{
 const h=setup(); h.set({migrated:false,legacy:true});
 for(const name of ['migrate','bootOn','backup','moonUpload'])assert.equal(h.nodes[name].disabled,true,name);
 h.set({migrated:true,legacy:false,running:false,wanted:true,tripped:true});
 assert.equal(h.nodes.stop.disabled,false);assert.equal(h.nodes.backup.disabled,true);
 h.c.ZT.act('stop');assert.equal(h.command(),'stop');
});
test('short-world HTTP API and actual menu hook; refresh on a failed mutation',()=>{
 const h=setup();h.set({running:true,api:true});h.nodes.worldId.value='123456789abcdef0';h.nodes.rootId.value='1234567890';
 h.c.ZT.orbit();assert.equal(h.requests.length,1);assert.equal(typeof h.c.menu_hook,'function');
 h.c.ZT.act('restart');h.last().reply({ok:false,message:'启动失败'});assert.equal(h.command(),'status');
 assert.equal(h.nodes.result.textContent,'启动失败');
});
test('do not present unknown latency or negative headroom as available resources',()=>{
 const h=setup();h.set({commitFree:-4000,peers:[{id:'abcdef1234',role:'PLANET',link:'RELAY',latency:-1}]});
 assert.equal(h.nodes.peers.children[0].children[3].textContent,'—');
 assert.match(h.nodes.stats.children[4].children[1].textContent,/超出/);
});
test('firmware has a real Loading target, native columns, dropdown stylesheet and global callback',()=>{
 const h=setup();
 for (const src of ['/form_style.css','/css/element.css','/res/softcenter.css']) assert.ok(h.html.includes('href="'+src+'"'),src);
 assert.ok(h.nodes.Loading);assert.match(h.html,/<table[^>]*class="content"[\s\S]+id="mainMenu"[\s\S]+<\/td>[\s\S]+id="tabMenu" class="submenuBlock"[\s\S]+<main id="ztplus"/);
 h.c.tabtitle=[''];h.c.tablink=[''];h.c.menu_hook();
 const index=h.c.tablink[0].indexOf('Module_ztplus.asp');
 assert.ok(index>0);assert.equal(h.c.tabtitle[0][index],'ZeroTier Plus');
});
test('ASUS sidebar uses the first menu entry, even after rebuilding the plugin tabs',()=>{
 const h=setup();
 for(let i=0;i<2;i++) {
   assert.equal(h.c.tablink[0][1],'Module_Softcenter.asp');
   assert.equal(h.c.tabtitle[0][1],'软件中心');
   assert.equal(h.c.tablink[0].filter(url=>url==='Module_ztplus.asp').length,1);
   h.c.menu_hook();
 }
});
test('header links directly to the software center without history or a status response',()=>{
 const h=setup();h.c.ZT.refresh();
 const header=h.html.match(/<header\b[^>]*>([\s\S]*?)<\/header>/)[1];
 assert.match(header,/<a\b[^>]*href="\/Module_Softcenter\.asp"[^>]*>[^<]*返回软件中心<\/a>/);
});
test('public IP and preferred physical endpoint are distinct; relay has no made-up IP',()=>{
 const h=setup();h.set({peers:[{id:'abc1234567',role:'LEAF',link:'DIRECT',latency:1,publicIp:'8.8.4.4',endpoint:'192.168.1.2:9993'},
  {id:'abc1234568',role:'LEAF',link:'RELAY',latency:-1}]});
 const cells=h.nodes.peers.children.map(tr=>tr.children.map(td=>td.textContent));
 assert.deepEqual(cells[0].slice(4),['8.8.4.4','192.168.1.2:9993']);assert.deepEqual(cells[1].slice(4),['—','—']);
});
test('managed routes never imply kernel installation, show duplicate targets, source and bridge state',()=>{
 const h=setup();h.set({networks:[{id:'abcdef0123456789',name:'<unsafe>',dev:'zt0',status:'OK',bridge:true,inBr0:false,ips:['10.1.1.1/24'],routes:[
 {target:'10.1.1.0/24',via:null,metric:0},{target:'192.168.2.0/24',via:'10.1.1.1',metric:0}]}],
 routes4:['192.168.2.0/24 via 10.1.1.2 dev zt0 metric 5000','192.168.2.0/24 via 10.2.2.2 dev br0 metric 2'],
 routes6:['default via fe80::1 dev eth0 metric 256 pref medium'],routesTruncated:true});
 h.c.ZT.tab('routes');assert.equal(h.nodes.overview.hidden,true);assert.equal(h.nodes.routes.hidden,false);
 const cells=id=>h.nodes[id].children.map(tr=>tr.children.map(td=>td.textContent).join(' '));
 assert.match(cells('managedRoutes')[0],/直连/);assert.match(cells('managedRoutes')[1],/10.1.1.1.*本机/);
 assert.equal(cells('kernel4').length,2);assert.ok(h.nodes.kernel4.children.every(tr=>tr.className==='sameTarget'));assert.match(cells('kernel4')[0],/zt0.*5000/);assert.match(cells('kernel4')[1],/br0.*2/);
 assert.match(cells('kernel6')[0],/fe80::1.*eth0.*256/);assert.match(h.nodes.routeNote.textContent,/截断/);
 assert.match(h.nodes.bridgeState.textContent,/已允许.*未接入/);assert.match(h.html,/回程路由/);assert.match(h.html,/Active Bridge/);
 h.set({networks:[],routes4:null,routes6:[],routesTruncated:false});assert.match(cells('kernel4')[0],/无法读取/);assert.match(cells('kernel6')[0],/暂无/);assert.equal(h.nodes.kernel6.children[0].children[0].colSpan,5);
 assert.doesNotMatch(h.nodes.bridgeState.textContent,/已允许/);assert.doesNotMatch(h.nodes.routeNote.textContent,/截断/);
});
test('route types and multipath text do not invent gateways or interpret markup',()=>{
 const h=setup();const raw='default nexthop via 10.0.1.1 dev eth0 nexthop via 10.0.2.1 dev eth1';
 h.set({routes4:['blackhole 192.0.2.0/24 metric 100',raw],routes6:['default from 2001:db8::/64 via fe80::1 dev eth0']});
 const rows=h.nodes.kernel4.children;assert.equal(rows[0].children[0].textContent,'192.0.2.0/24');
 assert.equal(rows[0].children[1].textContent,'—');assert.equal(rows[0].children[4].textContent,'blackhole');
 assert.equal(rows[1].children[0].textContent,raw);assert.match(h.nodes.kernel6.children[0].children[0].textContent,/ from /);
});
