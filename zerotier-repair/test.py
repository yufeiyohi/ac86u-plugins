"""Integration tests. Run in disposable Linux PID, mount and network namespaces (README)."""
import hashlib, os, pathlib, shutil, subprocess, tempfile, unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
FIX = Path(os.environ['FIXTURES'])
C = 'scripts/zerotier_config'
S = 'scripts/zerotier_status'
W = 'webs/Module_zerotier.asp'
NODE = '0001234567'
TARGET = dict(ZT_ROUTER_USER='routeradmin', ZT_ROUTER_IP='10.8.0.1', ZT_NODE_ID=NODE)

def md(data):
    return hashlib.md5(data).hexdigest()

def run(*args, **k):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, **k).stdout

class Repair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert os.getpid() == 1 and os.getuid() == 0, 'see README: use unshare -mnfp --mount-proc'
        cls.tmp = tempfile.TemporaryDirectory()
        cls.j = j = Path(cls.tmp.name)
        cls.k = j/'jffs/.koolshare'
        shutil.copytree(FIX,cls.k)
        (j/'koolshare').symlink_to('jffs/.koolshare')
        for d in ['proc','dev/net','tmp/upload','bin','koolshare/lib']:
            (j/d).mkdir(parents=True,exist_ok=True)
        for d,src in [('proc','/proc'),('jffs',j/'jffs'),('dev/null','/dev/null'),('dev/net/tun','/dev/null')]:
            if d.startswith('dev'): (j/d).touch()
            run('mount','--bind',src,j/d)
        busybox = shutil.which('busybox')
        if not busybox:
            raise RuntimeError('a static busybox is required')
        shutil.copy2(busybox,j/'bin/busybox')
        for x in run('busybox','--list').splitlines():
            if '/' not in x and not (j/'bin'/x).exists(): (j/'bin'/x).symlink_to('busybox')
        def stub(name,body):
            p=cls.k/'bin'/name
            p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755)
        stub('dbus','''[ "$1" = get ] || exit 77
case $2 in
  zerotier_enable) cat /enabled;;
  zerotier_version|softcenter_module_zerotier_version) echo 1.5.2;;
  zerotier_nat) echo 1;;
esac''')
        stub('nvram','echo RT-AC86U')
        stub('uname','echo aarch64')
        stub('curl','printf "%s\\n" "$*" >>/callbacks; [ ! -f /nocallback ]')
        stub('zerotier-cli','''[ "$1" = -D/koolshare/configs/zerotier-one ] || exit 1
[ ! -f /noapi ] || exit 1
case $2 in
 info) echo "200 info $(cat /node) 1.12.2 $(cat /state)";;
 listnetworks) echo '200 listnetworks 0123456789abcdef Test 00:00:00:00:00:00 OK PRIVATE zt1234 10.10.10.1/24';;
esac''')
        stub('mv','''if [ -f /fault ] && [ "${3:-$2}" = /koolshare/webs/Module_zerotier.asp ]; then rm /fault; exit 9; fi
exec /bin/mv "$@"''')
        cls.h=h=cls.k/'configs/zerotier-one'
        (h/'moons.d').mkdir(parents=True);(h/'networks.d').mkdir()
        for f in ['identity.secret','authtoken.secret','planet','moons.d/0000000000000001.moon','networks.d/0123456789abcdef.conf']:
            (h/f).write_text('TEST-ONLY-SENTINEL')
        (h/'identity.public').write_text(NODE+':0:test')
        (j/'spawn').write_text('')
        (j/'ssh').write_text('#!/bin/sh\nfor last do :; done\nexec chroot "$JAIL" /bin/sh -c "$last"\n');(j/'ssh').chmod(0o755)
        run('cc','-static','-x','c','-','-o',cls.k/'bin/zerotier-one',input=r'''
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
int main(int n,char** a){
 if(n!=3 || strcmp(a[1],"-d") || strcmp(a[2],"/koolshare/configs/zerotier-one") || !getenv("LD_LIBRARY_PATH") || strcmp(getenv("LD_LIBRARY_PATH"),"/koolshare/lib:/usr/lib:/lib")) return 6;
 FILE*f=fopen("/spawn","a");fputs("start\n",f);fclose(f);
 if(fork())return 0;
 chdir(a[2]);f=fopen("zerotier-one.pid","w");fprintf(f,"%d",getpid());fclose(f);
 f=fopen("zerotier-one.port","w");fprintf(f,"9993");fclose(f);
 if(!access("/die",F_OK)){fprintf(stderr,"std::bad_alloc\n");return 1;}
 for(;;)pause();
}''')
        cls.artifact=j/'repair.sh'
        from build import build
        run('/bin/sh', '-n', '-s', input=build(values=TARGET))
        # BusyBox may prefer its own applets over PATH; use explicit test stubs.
        body=build({'c728e646b8cd5cceb1bc2703cbec5c93':md((cls.k/'bin/zerotier-one').read_bytes()),'uname -m':'/koolshare/bin/uname -m','mv -f ':'/koolshare/bin/mv -f '}, values=TARGET)
        cls.artifact.write_text(body)
    @classmethod
    def tearDownClass(cls):
        for d in ['dev/net/tun','dev/null','proc','jffs']:run('umount',cls.j/d)
        cls.tmp.cleanup()
    def setUp(self):
        self.assertTrue(self.artifact.is_file(),'missing repair artifact: stock control path still active')
        for key in [C,S,W]:shutil.copy2(FIX/key,self.k/key)
        for f in ['noapi','die','nocallback','fault']:(self.j/f).unlink(missing_ok=True)
        for d in self.j.glob('jffs/.ac86u-zt*'):shutil.rmtree(d)
        for f,v in [('enabled','1'),('node',NODE),('state','OFFLINE'),('callbacks',''),('spawn','')]: (self.j/f).write_text(v)
        for f in ['zerotier-one.pid','zerotier-one.port']:(self.h/f).unlink(missing_ok=True)
        self.log=self.j/'tmp/upload/zerotier_log.txt'
    def tearDown(self):
        for p in Path('/proc').glob('[0-9]*/exe'):
            try:
                if p.samefile(self.k/'bin/zerotier-one'):os.kill(int(p.parent.name),15)
            except OSError:pass
        self.reap()
        self.assertIn((self.h/'identity.secret').read_text(),['TEST-ONLY-SENTINEL'])
    def reap(self):
        try:
            while os.waitpid(-1,os.WNOHANG)[0]:pass
        except ChildProcessError:pass
    def cmd(self,*args,ok=True):
        self.reap()
        env=dict(os.environ,PATH=f'{self.j}:/usr/sbin:/usr/bin:/bin',JAIL=str(self.j),SSH_CONNECTION='10.8.0.10 55555 10.8.0.1 1022')
        r=subprocess.run(args,env=env,capture_output=True,text=True,timeout=24)
        msg=r.stdout+r.stderr
        log=self.log.read_text() if self.log.exists() else ''
        self.assertEqual(r.returncode==0,ok,repr(args)+' '+msg+' LOG='+log)
        self.assertNotIn('TEST-ONLY-SENTINEL',msg)
        return msg
    def mac(self,act,ok=True):return self.cmd('/bin/sh',self.artifact,act,ok=ok)
    def router(self,*args,script=C,ok=True):return self.cmd('chroot',self.j,'/koolshare/'+script,*args,ok=ok)
    def originals(self):
        for f in (C,S,W):self.assertEqual(md((self.k/f).read_bytes()),md((FIX/f).read_bytes()))
    def test_read_only(self):
        self.assertIn('1.5.2',self.mac('check'));self.originals()
        self.assertEqual((self.j/'spawn').read_text(),'')
        self.assertFalse(list(self.j.glob('jffs/.ac86u-zt*')))
    def test_recover_install_and_rollback(self):
        self.assertIn('OFFLINE',self.mac('recover'));self.originals()
        self.mac('install');self.router('start');self.router('start_nat');self.router('start')
        self.assertEqual((self.j/'spawn').read_text(),'start\n')
        self.assertIn('OFFLINE',self.mac('check'))
        self.mac('rollback');self.originals();self.assertIn('OFFLINE',self.mac('check'))
    def test_web(self):
        self.mac('install');asp=(self.k/W).read_text()
        self.assertIn('web_restart',asp);self.assertNotIn("['zerotier_enable', 'zerotier_nat']",asp)
        self.router('246','web_submit');self.assertIn('XU6J03M6',self.log.read_text());self.assertIn('OFFLINE',self.log.read_text())
        (self.j/'state').write_text('ONLINE');self.router('247',script=S)
        cb=(self.j/'callbacks').read_text();self.assertIn('/_resp/246',cb);self.assertIn('/_resp/247',cb)
        self.assertIn('ONLINE',cb);self.assertIn(NODE,cb);self.assertEqual(cb.count('@@'),5)
        (self.j/'enabled').write_text('0');self.router('248','web_submit');self.router('start')
        self.assertEqual((self.j/'spawn').read_text(),'start\n');self.assertIn('XU6J03M6',self.log.read_text())
    def test_stop_guards_pid(self):
        self.mac('install');(self.h/'zerotier-one.pid').write_text('1');self.router('stop',ok=False)
        (self.h/'zerotier-one.pid').write_text(str(os.getpid()));self.router('stop',ok=False)
    def test_dead_child_is_failure(self):
        self.mac('install');(self.j/'die').touch();self.router('249','web_submit',ok=False)
        self.assertIn('XU6J03M6',self.log.read_text());self.assertNotIn('ONLINE',self.log.read_text());self.assertEqual((self.j/'enabled').read_text(),'1')
    def test_prevent_duplicate_when_api_down(self):
        self.mac('install');self.router('start');(self.j/'noapi').touch();self.router('start',ok=False)
        self.assertEqual((self.j/'spawn').read_text(),'start\n')
    def test_unknown_changes(self):
        (self.k/W).write_text('not a supported page');self.mac('install',False);self.assertEqual((self.k/W).read_text(),'not a supported page')
        self.assertEqual(md((self.k/C).read_bytes()),md((FIX/C).read_bytes()))
    def test_fail_midway(self):
        (self.j/'fault').touch();self.mac('install',False);self.originals()
    def test_block_drift_on_rollback(self):
        self.mac('install');(self.k/S).write_text('newer');self.mac('rollback',False);self.assertEqual((self.k/S).read_text(),'newer')
    def test_restart_and_callback_failure(self):
        self.mac('install');self.mac('install');self.router('321','web_submit');self.router('322','web_restart')
        self.assertEqual((self.j/'spawn').read_text(),'start\nstart\n')
        (self.j/'nocallback').touch();self.router('323','web_restart',ok=False)
        self.assertEqual((self.j/'spawn').read_text(),'start\nstart\n')
        self.assertIn('XU6J03M6',self.log.read_text())
    def test_lock_and_unknown_id(self):
        self.mac('install');lock=self.j/'tmp/.ac86u-zt-control';lock.mkdir()
        try:self.router('123','web_submit',ok=False)
        finally:lock.rmdir()
        self.router('../','web_submit',ok=False)
        self.assertEqual((self.j/'spawn').read_text(),'')
    def test_no_identity_no_launch(self):
        f=self.h/'identity.secret';f.rename(self.h/'saved')
        try:self.mac('recover',False);self.assertEqual((self.j/'spawn').read_text(),'')
        finally:(self.h/'saved').rename(f)
    def test_intent_and_guard(self):
        self.mac('install');(self.j/'enabled').write_text('0');self.router('start');self.router('start_nat')
        self.router('222','leave_network',ok=False);self.assertIn('XU6J03M6',self.log.read_text())
        self.assertEqual((self.j/'spawn').read_text(),'')

if __name__=='__main__':unittest.main(verbosity=2)
