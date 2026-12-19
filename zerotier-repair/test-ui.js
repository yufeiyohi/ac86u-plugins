// Run with Node against the transformed vendor page (no browser or router needed).
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const page = fs.readFileSync(0, 'utf8');
const main = page.match(/<script>\s*(var odm[\s\S]*?)<\/script>/)[1];
const ctx = vm.createContext({}, {codeGeneration: {strings:false, wasm:false}});
function run(code) {return vm.runInContext(code,ctx,{timeout:500});}
run(`var dom={},window={},action=null,cb,req=null,allowed=false;
function confirm(){return allowed;}
function alert(){}
function E(k){return dom[k] || (dom[k]={style:{},checked:false});}
function $(el){return {click:function(fn){if(el==='#zerotier_enable')cb=fn},resize:function(){}};}
$.ajax=function(o){req=o;action=JSON.parse(o.data);};function setTimeout(){};`);
run(main);
run('dbus = {zerotier_enable:"0",zerotier_nat:"1"};conf2obj();register_event();cb();');
assert.equal(run('action.method'),'zerotier_config');
assert.equal(run('action.params[0]'),'web_submit');
assert.equal(run('JSON.stringify(action.fields)'),'{"zerotier_enable":"1"}');
run('action=null;dbus.zerotier_enable="1";cb();');
assert.equal(run('action'),null);
run('save(true);');assert.equal(run('action'),null);
run('allowed=true;save(true);');assert.equal(run('action.params[0]'),'web_restart');
run('cb();'); assert.equal(run('action.fields.zerotier_enable'),'0');
run('get_proces_status();req.success({result:-1});req.success({result:"process@@@@@@node@@version@@OFFLINE"});');
assert.equal(run('dom.zerotier_status.innerHTML'),'process');
assert.match(run('dom.zerotier_info.innerHTML'),/node.+version.+OFFLINE/);
run('action=null;leave_network("nwid");');assert.equal(run('action'),null);
assert.equal((page.match(/id="zerotier_jion_btn"/g)||[]).length,1);
console.log('PASS: actual ASP actions, cancel, status, guarded network edits, DOM ids');
