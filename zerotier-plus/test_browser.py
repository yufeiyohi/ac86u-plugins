"""Offline Chrome smoke test. Emulate only the Koolcenter web bridge and menu assets."""
import base64
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import threading
import time
import unittest
import urllib.request
from websockets.sync.client import connect
import test_plugin as lab


class Browser(lab.Plugin):
    def test_chrome(self):
        self.install(False)
        root=self.root
        calls=[]
        class Bridge(http.server.BaseHTTPRequestHandler):
            def log_message(self,format,*args):pass
            def reply(self,kind,content):
                self.send_response(200)
                self.send_header('Content-Type',kind)
                self.end_headers();self.wfile.write(content)
            def do_GET(self):
                if self.path=='/Module_ztplus.asp':
                    self.reply('text/html; charset=utf-8',(root/'koolshare/webs/Module_ztplus.asp').read_bytes())
                elif self.path=='/Module_Softcenter.asp':
                    self.reply('text/html',b'<main id="software-center">Software Center</main>')
                elif self.path=='/state.js':
                    # Match RT-AC86U state.js: it requires Loading before menu rendering,
                    # then invokes a GLOBAL menu_hook rather than the function argument.
                    self.reply('text/javascript',b"""
                    var tabtitle=[''],tablink=[''];
                    function show_menu() {
                        document.getElementById('TopBanner').innerHTML =
                            '<div class="banner1"><a class="titlebtn">Logout</a><ul class="navigation"><li><dl><dt>Language</dt><dd>English</dd></dl></li></ul></div>';
                        document.getElementById('Loading').innerHTML = '<div id="loadingBlock"></div>';
                        if(typeof menu_hook !== 'function') throw Error('missing menu hook');
                        menu_hook();
                        // state.js uses the first visible tab's title as the sidebar destination.
                        var menu=document.createElement('div');
                        menu.className='menu menuClicked';
                        menu.title=tablink[0][1];
                        menu.innerHTML='<span class="menu_Icon menu_Softcenter"></span>Software Center';
                        menu.onclick=function(){location.href=this.title;};
                        document.getElementById('mainMenu').appendChild(menu);
                        var active=tablink[0].indexOf(location.pathname.slice(1));
                        document.getElementById('tabMenu').textContent=tabtitle[0][active];
                    }""")
                elif self.path in ['/index_style.css','/form_style.css','/css/element.css','/res/softcenter.css']:
                    # Optional static styles from a local firmware copy. Never package them.
                    css=os.getenv('ZTP_ASUS_CSS')
                    fallback={'/index_style.css':b'.content,.banner1{width:998px}.banner1{height:54px}.popup_bg{visibility:hidden}',
                              '/form_style.css':b'.navigation{position:absolute;margin:0 0 0 790px}.navigation li dd{display:none}.navigation li:hover dd{display:block}.titlebtn{float:left}'}
                    self.reply('text/css',(Path(css)/Path(self.path).name).read_bytes() if css else fallback.get(self.path,b''))
                else:self.reply('text/css' if self.path.endswith('.css') else 'text/javascript',b'')
            def do_POST(self):
                if self.path!='/_api/':return self.send_error(400)
                req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if req.get('method')!='ztplus_config' or req.get('fields')!='':return self.send_error(400)
                action,=req['params']; ident=str(req['id'])
                calls.append(action)
                response=root/'response';response.unlink(missing_ok=True)
                sp.run(['chroot',root,lab.S,ident,action],capture_output=True,timeout=30,check=True)
                args=response.read_text().splitlines()
                if args[-1]!='http://127.0.0.1:3030/_resp/'+ident:return self.send_error(502)
                # Koolcenter 1.9.67 interpolates the callback body without JSON escaping.
                self.reply('application/json', ('{"result": "'+args[-2]+'"}').encode())
        server=http.server.HTTPServer(('127.0.0.1',0),Bridge)
        self.addCleanup(server.server_close)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.shutdown)
        profile=root/'chrome'
        browser=shutil.which('google-chrome') or shutil.which('chromium')
        assert browser
        chrome=sp.Popen([browser,'--no-sandbox','--headless','--disable-background-networking',
                         '--disable-dev-shm-usage','--no-first-run','--disable-gpu','--remote-debugging-port=0',
                         '--user-data-dir='+str(profile),'about:blank'],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
        def shutdown():
            chrome.terminate();chrome.wait(10)
        self.addCleanup(shutdown)
        def wait(check,seconds=20):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if check():return
                time.sleep(.12)
            self.fail('timeout: '+str(calls))
        portfile=profile/'DevToolsActivePort'
        wait(portfile.exists)
        port=portfile.read_text().splitlines()[0]
        with urllib.request.urlopen('http://127.0.0.1:'+port+'/json',timeout=5) as r:
            ws=next(p['webSocketDebuggerUrl'] for p in json.load(r) if p['type']=='page')
        with connect(ws,open_timeout=5) as sock:
            seq=0
            def cdp(method,**params):
                nonlocal seq
                seq+=1;sock.send(json.dumps(dict(id=seq,method=method,params=params)))
                while True:
                    msg=json.loads(sock.recv(timeout=10))
                    if msg.get('id')==seq:
                        self.assertNotIn('error',msg)
                        return msg['result']
            def js(expression):
                result=cdp('Runtime.evaluate',expression=expression,returnByValue=True)
                self.assertNotIn('exceptionDetails',result)
                return result['result'].get('value')
            cdp('Page.navigate',url='http://127.0.0.1:%d/Module_ztplus.asp'%server.server_port)
            wait(lambda:js("document.querySelector('#result')?.textContent==='状态已更新'"))
            self.assertTrue(js("!!document.querySelector('#Loading #loadingBlock')"))
            self.assertEqual(js("document.querySelector('#mainMenu .menu_Softcenter').closest('.menu').title"),'Module_Softcenter.asp')
            self.assertIn('ZeroTier Plus',js("document.querySelector('#tabMenu').textContent"))
            self.assertEqual(js("getComputedStyle(document.querySelector('.navigation dd')).display"),'none')
            self.assertEqual(js("getComputedStyle(document.querySelector('.titlebtn')).float"),'left')
            self.assertEqual(js("getComputedStyle(document.querySelector('#Loading')).visibility"),'hidden')
            js('window.confirm=()=>true')
            def click(name):js("document.getElementById('%s').click()"%name)
            click('tab-maintenance')
            if os.getenv('ZTP_PREVIEW'):
                cdp('Emulation.setDeviceMetricsOverride',width=1080,height=1080,deviceScaleFactor=1,mobile=False)
                shot=cdp('Page.captureScreenshot',format='png',captureBeyondViewport=True)
                (Path(os.environ['ZTP_PREVIEW'])/'ztplus-setup.png').write_bytes(base64.b64decode(shot['data']))
            click('migrate')
            wait(lambda:js("document.getElementById('start').disabled===false"))
            click('tab-overview');click('start')
            wait(lambda:js("!document.getElementById('restart').disabled"))
            self.assertTrue(js('document.body.innerText.includes('+json.dumps(self.node)+')'))
            for width in (375,768,1280):
                cdp('Emulation.setDeviceMetricsOverride',width=width,height=1100,deviceScaleFactor=1,mobile=False)
                for tab in ['network','routes','advanced','maintenance','overview']:
                    click('tab-'+tab)
                    self.assertFalse(js("document.getElementById('%s').hidden"%tab))
                    self.assertTrue(js('document.documentElement.scrollWidth <= document.documentElement.clientWidth'),(width,tab))
                    self.assertTrue(js("document.querySelector('#ztplus').getBoundingClientRect().right<=document.documentElement.clientWidth"),(width,tab))
                    if width==375 and tab=='overview':
                        click('ztpMenuToggle');self.assertTrue(js("document.querySelector('#mainMenu').offsetWidth>0"));click('ztpMenuToggle')
                    self.assertEqual(js("getComputedStyle(document.querySelector('.navigation dd')).display"),'none')
                    if tab=='routes':self.assertTrue(js("document.querySelector('#kernel4').textContent.includes('192.0.2.0/24')"))
                    if width==1280:
                        self.assertTrue(js("document.querySelector('#mainMenu').getBoundingClientRect().right <= document.querySelector('#ztplus').getBoundingClientRect().left"))
                        self.assertTrue(js("document.querySelector('#ztplus').getBoundingClientRect().width >= 700"))
                    if tab=='routes' and os.getenv('ZTP_PREVIEW'):
                        shot=cdp('Page.captureScreenshot',format='png',captureBeyondViewport=True)
                        (Path(os.environ['ZTP_PREVIEW'])/f'ztplus-routes-{width}.png').write_bytes(base64.b64decode(shot['data']))
                if os.getenv('ZTP_PREVIEW'):
                    shot=cdp('Page.captureScreenshot',format='png',captureBeyondViewport=True)
                    (Path(os.environ['ZTP_PREVIEW'])/f'ztplus-{width}.png').write_bytes(base64.b64decode(shot['data']))
            js("scrollTo(0,0)")
            x,y=js("(()=>{const r=document.querySelector('.navigation dt').getBoundingClientRect();return [r.left+4,r.top+4]})()")
            cdp('Input.dispatchMouseEvent',type='mouseMoved',x=x,y=y)
            wait(lambda:js("getComputedStyle(document.querySelector('.navigation dd')).display==='block'"),3)
            cdp('Input.dispatchMouseEvent',type='mouseMoved',x=0,y=0)
            wait(lambda:js("getComputedStyle(document.querySelector('.navigation dd')).display==='none'"),3)
            # Replay only lab paths via the CLI fixture after testing real R2 status.
            # Verify both address types survive the unescaped Koolcenter callback.
            v6='2606:4700:4700::1111'
            (root/'test-peers').write_text(json.dumps([dict(address='1234567890',role='LEAF',latency=5,paths=[
                dict(address='192.168.1.2/9993',preferred=True,active=True,expired=False),
                dict(address=v6+'/53000',preferred=False,active=True,expired=False)])]))
            (root/'test-networks').write_text(json.dumps([dict(id=lab.NW,name='lab',status='OK',portDeviceName='zt0',
                bridge=True,assignedAddresses=['10.2.3.4/24'],routes=[dict(target='192.168.1.0/24',via='10.2.3.4',metric=0)])]))
            click('refresh');wait(lambda:js("!document.querySelector('#refresh').disabled"))
            self.assertEqual(js("[...document.querySelectorAll('#peers tr:first-child td')].slice(4).map(td=>td.textContent)"),[v6,'192.168.1.2:9993'])
            for width in [1280,375]:
                cdp('Emulation.setDeviceMetricsOverride',width=width,height=1100,deviceScaleFactor=1,mobile=False)
                for tab in ['routes','overview']:
                    click('tab-'+tab)
                    self.assertTrue(js('document.documentElement.scrollWidth <= document.documentElement.clientWidth'))
                    self.assertIn('本机',js("document.querySelector('#managedRoutes').textContent"))
            click('stop');wait(lambda:js("!document.getElementById('start').disabled"))
            self.assertEqual(calls,['status','migrate','status','start','status','status','stop','status'])
            # Start from a direct URL each time (no browser history dependency).
            before=len(calls)
            for width in (375,768,1280):
                cdp('Emulation.setDeviceMetricsOverride',width=width,height=1100,deviceScaleFactor=1,mobile=False)
                for sidebar in (True,False):
                    click('tab-routes')
                    if sidebar and not js("document.getElementById('mainMenu').offsetWidth"):
                        click('ztpMenuToggle')
                    target=("document.querySelector('#mainMenu .menu_Softcenter').closest('.menu')" if sidebar
                            else "document.querySelector('#ztplus header a')")
                    self.assertTrue(js(f'!!{target}?.offsetWidth'),(width,sidebar))
                    self.assertEqual(js(f'{target}.'+('title' if sidebar else 'pathname')).lstrip('/'),'Module_Softcenter.asp')
                    x,y=js(f"""(()=>{{const node={target}; node.scrollIntoView({{block:'center'}});
                        const r=node.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2];}})()""")
                    for kind in ('mousePressed','mouseReleased'):
                        cdp('Input.dispatchMouseEvent',type=kind,x=x,y=y,button='left',clickCount=1)
                    wait(lambda:js("location.pathname==='/Module_Softcenter.asp' && !!document.getElementById('software-center')"))
                    cdp('Page.navigate',url='http://127.0.0.1:%d/Module_ztplus.asp'%server.server_port)
                    wait(lambda:js("document.querySelector('#result')?.textContent==='状态已更新'"))
            self.assertEqual(calls[before:],['status']*6)
            print('Chrome: 375/768/1280, five tabs, sidebar and header navigation; controller calls:',calls)


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([Browser('test_chrome')]))
    raise SystemExit(not result.wasSuccessful())