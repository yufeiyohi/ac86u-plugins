"""Exercise the packaged ARM controller and R2 with synthetic identities, never the host network."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess as sp
import tarfile
import tempfile
import time
import unittest
from test_package import PACKAGE

NW = 'ff0000ffff000000'
APP = '/koolshare/ztplus'
CTL = APP+'/ctl'
S = '/koolshare/scripts/ztplus_config'
BOOT = '/koolshare/init.d/S97ztplus.sh'
REMOVE = '/koolshare/scripts/uninstall_ztplus.sh'


def run(*args, **kw):
    return sp.run(args, text=True, capture_output=True, timeout=100, check=True, **kw).stdout.strip()


def files(d):
    return {str(p.relative_to(d)): p.read_bytes() for p in d.rglob('*') if p.is_file()}


class Plugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getuid() or os.getpid() != 1 or os.listdir('/proc/self/net') == []:
            raise RuntimeError('use unshare -mnfp --mount-proc --kill-child')
        if [i['ifname'] for i in json.loads(run('ip','-j','link'))] != ['lo']:
            raise RuntimeError('not a fresh network namespace')
        if not PACKAGE.is_file():
            return
        os.umask(0o077)
        run('ip','link','set','lo','up')
        run('ip','link','add','eth0','type','dummy')
        run('ip','addr','add','192.0.2.1/24','dev','eth0')
        run('ip','link','set','eth0','up')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = j = Path(cls.tmp.name)
        cls.k = k = j/'jffs/.koolshare'
        for d in ['proc','tmp/upload','dev/net','bin','usr/sbin','etc','db','sys/class/net']:
            (j/d).mkdir(parents=True,exist_ok=True)
        for d in ['bin','scripts','init.d','webs','configs','res']:
            (k/d).mkdir(parents=True,exist_ok=True)
        (j/'koolshare').symlink_to('jffs/.koolshare')
        run('mount','--bind',j/'jffs',j/'jffs')
        cls.addClassCleanup(run,'umount',j/'jffs')
        cls.mounts = ['proc','dev/null','dev/urandom','dev/random','dev/net/tun']
        for d in cls.mounts:
            if d.startswith('dev/'): (j/d).touch()
            run('mount','--bind','/'+d,j/d)
            cls.addClassCleanup(run,'umount',j/d)
        (j/'etc/mtab').symlink_to('/proc/mounts')
        bb = os.environ.get('BB','/usr/bin/busybox')
        shutil.copy2(bb,j/'bin/busybox')
        for applet in run(bb,'--list').splitlines():
            if '/' not in applet and applet!='busybox': (j/'bin'/applet).symlink_to('busybox')
        shutil.copy2(os.environ.get('QEMU','/usr/bin/qemu-aarch64-static'),j/'bin/qemu')
        def script(path,body):
            path.write_text('#!/bin/sh\n'+body+'\n'); path.chmod(0o755)
        script(k/'bin/dbus','''case $1 in
get) [ ! -e /db/$2 ] || cat /db/$2;;
set) if [ -e /dbfail ]; then
    if cmp -s /tmp/ztplus/app/ctl /koolshare/ztplus/ctl && cmp -s /tmp/ztplus/webs/Module_ztplus.asp /koolshare/webs/Module_ztplus.asp; then touch /db/swapped; fi
    exit 9
fi; echo "${2#*=}" > /db/"${2%%=*}";;
remove) rm -f /db/"$2";; *) exit 1;; esac''')
        script(k/'bin/nvram','case $2 in productid) cat /model;;lan_ipaddr) echo 192.0.2.1;;lan_netmask) echo 255.255.255.0;;lan_ifname) echo br0;;esac')
        script(k/'bin/uname','echo aarch64')
        script(k/'bin/cru','case $1 in a) echo "$3" > /job;; d) rm -f /job;;l) [ ! -f /job ] || cat /job;; esac')
        script(k/'bin/curl','printf "%s\\n" "$@" > /response; [ ! -e /curlfail ]')
        script(k/'bin/iptables','echo "$*" >> /iptables; exit 1')
        script(j/'usr/sbin/openssl','''[ "$1 $2" = "dgst -sha256" ] || exit 9
s=$(/bin/busybox sha256sum "$3") || exit 1; echo "SHA256($3)= ${s%% *}"''')
        with tarfile.open(PACKAGE) as tar:
            tar.extractall(j/'tmp', filter='data')
        src = j/'tmp/ztplus/app'
        # No global binfmt changes: wrap the ARM controller, then supervise the ARM
        # child with a native process so /proc/PID/exe identifies our executable.
        install = src.parent/'install.sh'
        ctl_hash = hashlib.sha256((src/'ctl').read_bytes()).hexdigest()
        (src/'ctl').rename(src/'ctl.arm')
        shutil.copy2(src/'ctl.arm',j/'bin/ctl.arm')
        script(src/'ctl','exec /bin/qemu -cpu cortex-a53 -r 4.1.27 /bin/ctl.arm "$@"')
        # BusyBox may dispatch built-in uname before the test PATH.
        install.write_text(install.read_text().replace('uname -m','/koolshare/bin/uname -m').replace(
            ctl_hash,hashlib.sha256((src/'ctl').read_bytes()).hexdigest()))
        shutil.copy2(src/'ztplus-one',j/'bin/r2')
        run('cc','-Os','-static','-x','c','-','-o',j/'bin/proxy',input=r'''
#include <unistd.h>
#include <signal.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <errno.h>
static volatile sig_atomic_t pid;
static void stop(int sig){ if(pid>1)kill(pid,sig); }
int main(int argc,char **argv){
 char *a[32]={"/bin/qemu","-cpu","cortex-a53","-r","4.1.27","/bin/r2"};
 if(argc>25)return 2;
 for(int i=1;i<argc;i++)a[i+5]=argv[i];
 if(!strcmp(argv[1],"-q") && !access("/noapi",F_OK))return 1;
 if(argc==5 && !strcmp(argv[1],"-q") && !strcmp(argv[3],"-j")){
  if(!strcmp(argv[4],"listpeers") && !access("/test-peers",F_OK))execl("/bin/cat","cat","/test-peers",(char*)0);
  if(!strcmp(argv[4],"listnetworks") && !access("/test-networks",F_OK))execl("/bin/cat","cat","/test-networks",(char*)0);
 }
 if(strcmp(argv[1],"-p9993")){execv(a[0],a);return 2;}
 if(!access("/crash",F_OK))return 3;
 signal(SIGTERM,stop); pid=fork();
 if(!pid){prctl(PR_SET_PDEATHSIG,SIGTERM);execv(a[0],a);_exit(2);}
 int w; while(waitpid(pid,&w,0)<0 && errno==EINTR){} return 0;
}''')
        p = j/'fixture'; p.mkdir()
        def core(*args):
            return run(j/'bin/qemu','-cpu','cortex-a53',j/'bin/r2','-i',*args,cwd=p)
        core('generate','identity.secret','identity.public')
        core('generate','root.secret','root.public')
        cls.node = (p/'identity.public').read_text().split(':')[0]
        cls.moonid = (p/'root.public').read_text().split(':')[0].zfill(16)
        for kind in ('planet','moon'):
            world = json.loads(core('initmoon','root.public'))
            world['worldType'] = kind
            world['roots'][0]['stableEndpoints'] = ['192.0.2.2/9993']
            (p/'world.json').write_text(json.dumps(world))
            core('genmoon','world.json')
            # 1.16.2 genmoon writes the .moon suffix for both world types.
            (p/(cls.moonid+'.moon')).rename(p/kind)
        cls.legacy=k/'configs/zerotier-one'
        cls.data=k/'configs/ztplus'
        cls.h=cls.data/'home'

    def setUp(self):
        self.assertTrue(PACKAGE.is_file(), 'no plugin archive for offline installation')
        j=self.root
        for d in (self.data,self.legacy,j/'tmp/.ztplus',self.k/'ztplus',j/'db'):
            if d.is_dir():shutil.rmtree(d)
        for d in ['scripts','webs','init.d','res']:
            for f in (self.k/d).glob('*ztplus*'):f.unlink()
        for f in ['dbfail','job','noapi','crash','response','curlfail','iptables','test-peers','test-networks']:(j/f).unlink(missing_ok=True)
        (j/'db').mkdir();(j/'model').write_text('RT-AC86U')
        (j/'db/zerotier_enable').write_text('0')
        (j/'db/softcenter_module_zerotier_version').write_text('1.5.3')
        old=self.legacy
        (old/'networks.d').mkdir(parents=True);(old/'moons.d').mkdir()
        for f in ['identity.public','identity.secret','planet']:shutil.copyfile(j/'fixture'/f,old/f)
        shutil.copyfile(j/'fixture/moon',old/'moons.d'/(self.moonid+'.moon'))
        (old/'networks.d'/(NW+'.conf')).touch()
        (old/'networks.d'/(NW+'.local.conf')).write_text('allowManaged=1\nallowDefault=0\nallowGlobal=0\nallowDNS=0\n')
        (old/'authtoken.secret').write_text('NEVER-RETURN-OR-IMPORT')
        (old/'zerotier-one.pid').write_text('999999')
        self.orig=files(old)

    def tearDown(self):
        if (self.k/'ztplus/ctl').exists():self.call(CTL,'stop',ok=None)
        self.assertTrue(files(self.legacy)==self.orig, 'legacy configuration changed')
        for p in Path('/proc').glob('[0-9]*/exe'):
            try:
                if p.samefile(self.k/'ztplus/ztplus-one'): os.kill(int(p.parent.name),signal.SIGTERM)
            except OSError: pass

    def call(self,*args,ok=True):
        try:
            while os.waitpid(-1,os.WNOHANG)[0]:pass
        except ChildProcessError:pass
        p=sp.run(['chroot',self.root,*args],capture_output=True,text=True,timeout=35,
                 env={'PATH':'/koolshare/bin:/usr/sbin:/usr/bin:/sbin:/bin'})
        reply=p.stdout+p.stderr
        self.assertNotIn('NEVER-RETURN-OR-IMPORT',reply)
        self.assertNotIn(self.orig['identity.secret'].decode(),reply)
        if ok is not None:self.assertEqual(p.returncode==0,ok,repr(args)+' '+reply[:500])
        return p.stdout

    def ctl(self,action,ok=True):
        r=json.loads(self.call(CTL,action,ok=ok));self.assertEqual(r['ok'],ok,r);return r.get('data',{})

    def install(self,migrate=True):
        self.call('/tmp/ztplus/install.sh')
        app=self.k/'ztplus'
        self.assertEqual((app/'ztplus-one').read_bytes(),(self.root/'bin/r2').read_bytes())
        shutil.copy2(self.root/'bin/proxy',app/'ztplus-one')
        (app/'core.sum').write_text(hashlib.sha256((app/'ztplus-one').read_bytes()).hexdigest()+'\n')
        if migrate:self.ctl('migrate')

    def test_install_without_command_builtin(self):
        # The RT-AC86U firmware builds BusyBox ash without the command builtin.
        self.call('/bin/sh','-c','command() { return 127; }; . /tmp/ztplus/install.sh')
        self.assertEqual((self.root/'db/softcenter_module_ztplus_install').read_text().strip(),'1')
        self.assertFalse(self.ctl('status')['running'])

    def upgrade_fixture(self, previous='0.1.0'):
        # These builds of static BusyBox need a standalone flock applet.
        if not (self.root/'bin/flock').exists():
            run('cc','-Os','-static','-x','c','-','-o',self.root/'bin/flock',input="""
#include <stdlib.h>
#include <sys/file.h>
int main(int n,char **v){return n!=3 || flock(atoi(v[2]), LOCK_EX|LOCK_NB)!=0;}
""")
        self.install(); self.ctl('backup')
        for name in ('ztplus-one','core.sum'):
            shutil.copy2(self.root/'tmp/ztplus/app'/name,self.k/'ztplus'/name)
        self.version=self.root/'db/softcenter_module_ztplus_version'
        self.version.write_text(previous)
        (self.root/'db/ztplus_enable').write_text('1')
        self.app=self.k/'ztplus'
        self.page=self.k/'webs/Module_ztplus.asp'
        self.control=self.app/'ctl'
        self.installer=self.root/'tmp/ztplus/install.sh'
        script=self.installer.read_text()
        self.addCleanup(self.installer.write_text,script)
        # Supply a stand-in previous build without distributing old binaries.
        digests={
            '0.1.0':('de899a9d682f6669dca63c219ab39e918a10287a86967a65992e97a6ced40dba',
                     '4fdcb118209da01ff84618a03fa1ab2af4b18b02d832073284758051eeeb4f1b'),
            '0.1.1':('c0955aa6fe2b23952e3eeb8cd98a97ef9204c2503e90091494543594aea7468a',
                     '048c8920b8b0da98ce9789764207ae9bd1628448596747c86ef4f76ced0a0ae1'),
            '0.1.2':('62a7df3e3103537985208aed696f66f4f259651fb9a9055fe93a0f45db05ee6f',
                     'f83a222fa4c3556d360e368badb8e63b12238d676e02a258d49d1848ac78b203'),
        }
        for path,digest in zip((self.control,self.page),digests[previous]):
            path.write_bytes(path.read_bytes()+b'\n# previous build\n')
            script=script.replace(digest,hashlib.sha256(path.read_bytes()).hexdigest())
        self.installer.write_text(script)
        self.state=files(self.data)
        self.core_inode=(self.app/'ztplus-one').stat().st_ino

    def check_preserved(self):
        self.assertTrue(files(self.data)==self.state)
        self.assertEqual((self.root/'db/ztplus_enable').read_text().strip(),'1')
        self.assertEqual((self.app/'ztplus-one').stat().st_ino,self.core_inode)
        self.assertFalse((self.k/'.ztplus-install').exists())
        self.assertFalse((self.root/'iptables').exists())

    def test_offline_upgrade(self):
        self.check_upgrade('0.1.0')

    def test_offline_upgrade_from_011(self):
        self.check_upgrade('0.1.1')

    def test_offline_upgrade_from_012(self):
        self.check_upgrade('0.1.2')

    def check_upgrade(self,previous):
        self.upgrade_fixture(previous)
        for _ in range(2):
            self.version.unlink()  # Koolcenter clears the DB version before invoking install.sh.
            self.call('/tmp/ztplus/install.sh')
            self.assertEqual(self.version.read_text().strip(),(self.installer.parent/'version').read_text().strip())
            self.assertTrue(self.control.read_bytes()==(self.installer.parent/'app/ctl').read_bytes())
            self.assertTrue(self.page.read_bytes()==(self.installer.parent/'webs/Module_ztplus.asp').read_bytes())
            self.check_preserved()

    def test_offline_upgrade_db_failure(self):
        self.upgrade_fixture()
        before=files(self.app),self.page.read_bytes()
        (self.root/'dbfail').touch()
        self.call('/tmp/ztplus/install.sh',ok=False)
        self.assertTrue((self.root/'db/swapped').exists(), 'failure must occur after both renames')
        self.assertTrue(before==(files(self.app),self.page.read_bytes()))
        self.assertEqual(self.version.read_text().strip(),'0.1.0')
        self.check_preserved()

    def test_offline_upgrade_drift_and_lock(self):
        self.upgrade_fixture()
        self.version.unlink()
        with (self.data/'.lock').open() as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            self.call('/tmp/ztplus/install.sh',ok=False)
        self.assertTrue(self.version.exists(),'restore version on busy device')
        self.assertEqual(self.version.read_text().strip(),'0.1.0')
        for path in (self.page,self.control,self.app/'firewall.sh',self.app/'ztplus-one'):
            old=path.read_bytes();path.write_bytes(old+b'local')
            try:
                # The offline wrapper removes the install flag specifically for exit 1.
                self.call('/bin/sh','-c','/tmp/ztplus/install.sh; test "$?" = 2')
                self.assertTrue(path.read_bytes()==old+b'local')
            finally:path.write_bytes(old)
        self.check_preserved()

    def test_install_and_remove(self):
        (self.root/'model').write_text('NOT-AC86U');self.call('/tmp/ztplus/install.sh',ok=False)
        self.assertFalse((self.k/'ztplus').exists());(self.root/'model').write_text('RT-AC86U')
        (self.root/'dbfail').touch();self.call('/tmp/ztplus/install.sh',ok=False)
        self.assertFalse((self.k/'ztplus').exists());(self.root/'dbfail').unlink()
        self.install(False);self.call(BOOT,'start');self.ctl('start',False)
        s=self.ctl('status');self.assertFalse(s['running'] or s['migrated'] or s['boot'] or s['guard'])
        self.assertEqual(s['lan'],'off');self.assertFalse((self.root/'iptables').exists())
        self.ctl('migrate');self.ctl('migrate',False)
        self.assertEqual((self.h/'identity.secret').read_bytes(),self.orig['identity.secret'])
        self.assertFalse((self.h/'authtoken.secret').exists() or (self.h/'zerotier-one.pid').exists())
        self.assertEqual(self.h.stat().st_mode & 0o777,0o700)
        self.assertEqual((self.h/'identity.secret').stat().st_mode & 0o777,0o600)
        before=files(self.data);self.call(REMOVE);self.assertEqual(files(self.data),before)
        self.assertFalse((self.k/'ztplus').exists());self.assertFalse((self.k/'webs/Module_ztplus.asp').exists())
        self.install(False);self.assertTrue(self.ctl('status')['migrated'])

    def test_reject_legacy_symlink_wrong_identity_and_unsafe_routes(self):
        self.install(False)
        flag=self.root/'db/zerotier_enable';flag.write_text('1');self.ctl('migrate',False);flag.write_text('0')
        for name,bad in [('planet',b'bad'),('identity.public',(self.root/'fixture/root.public').read_bytes()),
                         ('networks.d/'+NW+'.local.conf',b'allowDefault=1\n')]:
            p=self.legacy/name;p.write_bytes(bad)
            try:self.ctl('migrate',False);self.assertFalse(self.h.exists())
            finally:p.write_bytes(self.orig[name])
        p=self.legacy/'identity.secret';p.unlink();p.symlink_to('/fixture/identity.secret')
        try:self.ctl('migrate',False)
        finally:p.unlink();p.write_bytes(self.orig['identity.secret'])
        self.ctl('migrate');flag.write_text('1');self.ctl('start',False)
        flag.write_text('0');(self.h/'identity.secret').unlink();self.ctl('start',False)
        self.assertFalse((self.h/'identity.secret').exists())

    def test_backup_world_restore(self):
        self.install();self.ctl('restore',False);self.ctl('backup')
        self.assertTrue(self.ctl('status')['backup'])
        for kind in ['planet','moon']:
            upload=self.root/('tmp/upload/ztplus-01234567.'+kind)
            upload.write_bytes(b'bad');self.ctl(kind+':01234567',False)
            shutil.copyfile(self.root/'fixture'/kind,upload);self.ctl(kind+':01234567')
            self.assertFalse(upload.exists())
        self.ctl('planetreset');self.ctl('boot:1');(self.h/'planet').write_bytes(b'bad')
        self.ctl('restore');self.assertFalse(self.ctl('status')['boot'])
        self.assertEqual((self.h/'planet').read_bytes(),self.orig['planet'])
        self.assertEqual((self.h/'identity.secret').read_bytes(),self.orig['identity.secret'])

    def test_web_and_lock(self):
        self.install();self.call(S,'1234','status')
        p=self.root/'response';reply=p.read_text();self.assertIn('/_resp/1234',reply);self.assertIn('migrated',reply)
        self.assertNotIn('secret',reply);self.assertNotIn('NEVER-RETURN-OR-IMPORT',reply)
        for args in [('12/3','status'),('start',),('8','tick'),('8','startup'),('8','core-rollback'),('8','join:$(id)'),('8','start','stop')]:
            self.call(S,*args,ok=False)
        for c in ['leave:../../foo','orbit:1:2','moon:../x','lan:nat:wrong','boot:2','deorbit:1111111122222222']:
            self.ctl(c,False)
        with (self.data/'.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX);self.ctl('boot:1',False)
        self.assertFalse(self.ctl('status')['boot'])

    def test_status_routes(self):
        self.install();before=run('ip','-4','route','show','table','main')
        s=self.ctl('status')
        self.assertIn('routes4',s);self.assertIn('routes6',s)
        self.assertTrue(any('192.0.2.0/24' in r and 'eth0' in r for r in s['routes4']),s)
        self.assertFalse(s['routesTruncated']);self.assertEqual(run('ip','-4','route','show','table','main'),before)
        self.assertFalse((self.root/'iptables').exists())
        ip=self.k/'bin/ip';ip.write_text('#!/bin/sh\n[ "$1" = -4 ] || exit 1\ni=0; while [ $i -lt 300 ]; do echo default via 192.0.2.2 dev eth0; i=$((i+1)); done\n');ip.chmod(0o755)
        self.addCleanup(ip.unlink)
        s=self.ctl('status');self.assertTrue(s['routesTruncated']);self.assertLess(len(s['routes4']),300);self.assertIsNone(s['routes6'])

    def test_status_paths_and_managed_routes(self):
        self.install();self.ctl('start')
        def path(addr,preferred=False,active=True):
            return dict(address=addr,active=active,expired=not active,preferred=preferred,localSocket='never-forward')
        paths=[[path('192.168.2.2/9993',True),path('8.8.4.4/32000')],
               [path('2606:4700:4700::1111/1234',True)], [path('8.8.8.8/9993',True,False)],
               [path('1.1.1.1/9993',True)], [path('100.64.1.1/8080',True)],
               [path('127.0.0.1/9993',True),path('2001:db8::1/9993'),path('<invalid>/9993')],
               [path('10.0.0.1/9993',True),path('8.8.8.8/9993',False,False)],[]]
        peers=[dict(address=f'{i+1:010x}',role='LEAF',latency=1,paths=items,tunneled=i==3) for i,items in enumerate(paths)]
        (self.root/'test-peers').write_text(json.dumps(peers))
        net=dict(id=NW,name='lab',status='OK',portDeviceName='zt0',assignedAddresses=['10.1.1.1/24'],bridge=True,
                 routes=[dict(target='10.1.1.0/24',via=None,metric=0,extra='never-forward'),dict(target='::/0',via='fc00::1',metric=1)])
        (self.root/'test-networks').write_text(json.dumps([net]))
        br=self.root/'sys/class/net/br0/brif';br.mkdir(parents=True,exist_ok=True);self.addCleanup(shutil.rmtree,br.parent)
        dev=self.root/'sys/class/net/zt0';dev.mkdir();self.addCleanup(dev.rmdir)
        s=self.ctl('status');self.assertEqual(len(s['peers']),len(paths));p=s['peers']
        self.assertIn('publicIp',p[0]);self.assertEqual(p[0]['publicIp'],'8.8.4.4');self.assertEqual(p[0]['endpoint'],'192.168.2.2:9993')
        self.assertEqual(p[1]['endpoint'],'[2606:4700:4700::1111]:1234');self.assertEqual(p[1]['publicIp'],'2606:4700:4700::1111')
        for i in range(2,len(paths)): self.assertFalse(p[i]['publicIp'],p[i])
        for i in (2,3,7):self.assertFalse(p[i]['endpoint']);self.assertEqual(p[i]['link'],'RELAY')
        n=s['networks'][0];self.assertTrue(n['bridge']);self.assertIs(n['inBr0'],False)
        self.assertIsNone(n['routes'][0]['via']);self.assertEqual(n['routes'][1]['via'],'fc00::1');self.assertNotIn('never-forward',json.dumps(s))
        (br/'zt0').mkdir();self.assertIs(self.ctl('status')['networks'][0]['inBr0'],True)
        self.assertFalse((self.root/'iptables').exists())

    def test_real_r2(self):
        self.install();self.ctl('start');s=self.ctl('status')
        self.assertTrue(s['running'] and s['api'],s);self.assertEqual(s['node'],self.node)
        self.assertIn(NW,[n['id'] for n in s['networks']]);self.assertIn(self.moonid,[m['id'] for m in s['moons']])
        self.assertEqual((self.h/'zerotier-one.port').read_text().strip(),'9993')
        self.ctl('backup',False);self.ctl('restore',False);self.call(REMOVE,ok=False)
        self.ctl('start');self.assertEqual(self.ctl('status')['pid'],s['pid'])
        self.ctl('leave:'+NW);self.assertNotIn(NW,[n['id'] for n in self.ctl('status')['networks']])
        self.ctl('join:'+NW);self.assertIn(NW,[n['id'] for n in self.ctl('status')['networks']])
        self.ctl('deorbit:'+self.moonid)
        self.assertNotIn(self.moonid,[m['id'] for m in self.ctl('status')['moons']])
        self.ctl('orbit:'+self.moonid+':'+self.moonid[-10:])
        self.ctl('lan:nat:'+NW,False)  # IPv6-only network: no broad v4 rule
        self.ctl('guard:1')
        (self.root/'noapi').touch();self.ctl('start',False);self.ctl('tick');s2=self.ctl('status')
        self.assertTrue(s2['running'] and not s2['api']);self.assertEqual(s['pid'],s2['pid'])
        (self.root/'noapi').unlink();self.ctl('restart');self.assertNotEqual(s['pid'],self.ctl('status')['pid'])
        self.ctl('stop');self.ctl('tick');self.assertFalse(self.ctl('status')['running'])
        self.assertEqual((self.h/'identity.secret').read_bytes(),self.orig['identity.secret'])

    def test_guard(self):
        self.install();self.ctl('boot:1');self.ctl('guard:1');self.call(BOOT,'start');s=self.ctl('status')
        self.assertTrue(s['boot'] and s['guard'] and s['running'])
        self.assertIn('tick',(self.root/'job').read_text())
        self.ctl('tick');self.assertEqual(self.ctl('status')['pid'],s['pid'])
        os.kill(s['pid'],signal.SIGTERM);time.sleep(2);self.ctl('tick')
        s2=self.ctl('status');self.assertTrue(s2['running']);self.assertNotEqual(s['pid'],s2['pid'])
        self.ctl('stop');self.ctl('tick');self.assertFalse(self.ctl('status')['running'])
        self.call(BOOT,'start');pid=self.ctl('status')['pid'];os.kill(pid,signal.SIGTERM);time.sleep(2)
        (self.root/'crash').touch()
        for _ in range(4):self.call(CTL,'tick',ok=None)
        self.assertTrue(self.ctl('status')['tripped']);self.ctl('resetguard');self.ctl('stop')
        self.assertFalse(self.ctl('status')['tripped'])

    def test_cancel_pending_and_conflicts(self):
        self.install();self.ctl('guard:1');self.ctl('start')
        s=self.ctl('status');self.assertTrue(s.get('wanted'))
        os.kill(s['pid'],signal.SIGTERM);time.sleep(2)
        self.assertFalse(self.ctl('status')['running']);self.ctl('restore',False)
        self.ctl('stop');self.ctl('tick');self.assertFalse(self.ctl('status')['wanted'])
        self.ctl('start');(self.root/'db/zerotier_enable').write_text('1')
        self.ctl('tick',False);s=self.ctl('status');self.assertFalse(s['running'] or s['wanted'])
        self.assertTrue(s['legacy'])

    def hide_tun(self, outcome='mv /dev/parked /dev/net'):
        # Hide only this chroot's bind mount. Never invoke the host's module loader.
        dev=self.root/'dev'; parked=dev/'parked'; net=dev/'net'
        net.rename(parked)
        def restore():
            if parked.exists(): parked.rename(net)
        self.addCleanup(restore)
        loader=self.root/'sbin/modprobe'; loader.parent.mkdir(exist_ok=True)
        loader.write_text('#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = tun ] || exit 2\n'
                          'echo tun >> /loads\n'+outcome+'\n')
        loader.chmod(0o755)
        self.addCleanup(loader.unlink)
        log=self.root/'loads';self.addCleanup(log.unlink,missing_ok=True)
        return log

    def test_tun_manual_and_idempotent(self):
        self.install();log=self.hide_tun()
        self.ctl('status');self.ctl('tick');self.call(BOOT,'start')
        self.assertFalse(log.exists())  # boot disabled, no run requested
        self.ctl('start');s=self.ctl('status');self.assertTrue(s['api'])
        self.ctl('start');self.assertEqual(self.ctl('status')['pid'],s['pid'])
        self.ctl('stop');self.ctl('start');self.assertEqual(log.read_text(),'tun\n')

    def test_tun_boot_and_guard(self):
        self.install();self.ctl('boot:1');self.ctl('guard:1');log=self.hide_tun()
        self.call(BOOT,'start');s=self.ctl('status');self.assertTrue(s['api'])
        os.kill(s['pid'],signal.SIGTERM);time.sleep(2)
        (self.root/'dev/net').rename(self.root/'dev/parked')
        self.ctl('tick');s2=self.ctl('status');self.assertTrue(s2['api'])
        self.assertNotEqual(s['pid'],s2['pid']);self.assertEqual(log.read_text(),'tun\ntun\n')

    def test_tun_loader_failure(self):
        self.install();log=self.hide_tun('exit 1')
        reply=json.loads(self.call(CTL,'start',ok=False))
        self.assertIn('TUN',reply['message']);self.assertEqual(log.read_text(),'tun\n')
        s=self.ctl('status');self.assertFalse(s['running'] or s['wanted'] or (self.root/'job').exists())

    def test_tun_loader_must_produce_device(self):
        self.install();log=self.hide_tun('exit 0');self.ctl('start',False)
        self.assertEqual(log.read_text(),'tun\n');self.assertFalse(self.ctl('status')['running'])

    def test_tun_wrong_device_and_symlink(self):
        self.install();log=self.hide_tun();net=self.root/'dev/net';net.mkdir()
        self.addCleanup(net.rmdir);tun=net/'tun';tun.touch();self.addCleanup(tun.unlink,missing_ok=True)
        self.ctl('start',False)
        run('mount','--bind','/dev/null',tun)
        try:self.ctl('start',False)
        finally:run('umount',tun)
        tun.unlink();tun.symlink_to('/dev/parked/tun');self.ctl('start',False)
        self.assertFalse(log.exists() or self.ctl('status')['running'])

    def test_nonlocal_udp_same_port(self):
        self.check_nonlocal_udp()

    def test_nonlocal_udp_with_namespace_freebind(self):
        # Only the temporary network namespace is affected. A probe bind to a
        # remote address now succeeds even without per-socket IP_FREEBIND.
        key='net.ipv4.ip_nonlocal_bind'
        previous=run('sysctl','-n',key)
        self.addCleanup(run,'sysctl','-qw',key+'='+previous)
        run('sysctl','-qw',key+'=1')
        # A transparent proxy's policy table is not the kernel local table.
        route=('local','default','dev','lo','table','100')
        run('ip','route','add',*route)
        self.addCleanup(run,'ip','route','del',*route)
        self.check_nonlocal_udp()

    def check_nonlocal_udp(self):
        self.install()
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as peer:
            peer.setsockopt(socket.IPPROTO_IP,getattr(socket,'IP_FREEBIND',15),1)
            peer.bind(('198.51.100.5',9993))
            self.ctl('start');self.assertTrue(self.ctl('status')['api'])
            self.assertEqual(peer.getsockname(),('198.51.100.5',9993))
            self.assertRegex(run('ss','-H','-lun','sport = :9993'),r'192\.0\.2\.1(?:%eth0)?:9993')

    def test_route_only_local_udp_blocks_before_loading_tun(self):
        self.install();log=self.hide_tun()
        # A local route makes these addresses bindable without assigning them
        # to any interface. Cover both a host route and a whole local prefix.
        for prefix,address in [('198.51.100.9/32','198.51.100.9'),('203.0.113.0/24','203.0.113.4')]:
            route=('local',prefix,'dev','lo','table','local')
            run('ip','route','add',*route)
            self.addCleanup(run,'ip','route','del',*route)
            with self.subTest(prefix=prefix), socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as other:
                other.bind((address,9993))
                reply=json.loads(self.call(CTL,'start',ok=False))
                self.assertIn('9993',reply['message'])
                self.assertFalse(log.exists())

    def test_local_ports_block_before_loading_tun(self):
        self.install();log=self.hide_tun()
        run('ip','addr','add','192.0.2.9/24','brd','+','dev','eth0')
        self.addCleanup(run,'ip','addr','del','192.0.2.9/24','dev','eth0')
        for address in ('0.0.0.0','127.0.0.2','192.0.2.1','192.0.2.9','192.0.2.255'):
            with self.subTest(address=address), socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as other:
                other.bind((address,9993));self.ctl('start',False)
        with socket.socket() as other:
            other.bind(('127.0.0.1',9993));other.listen();self.ctl('start',False)
        self.assertFalse(log.exists())

    def test_port_tamper_and_wrong_pid(self):
        from contextlib import closing
        self.install()
        with closing(socket.socket(socket.AF_INET,socket.SOCK_DGRAM)) as other:
            other.bind(('127.0.0.1',9993));self.ctl('start',False)
        with sp.Popen(['sleep','45']) as other:
            try:
                (self.h/'zerotier-one.pid').write_text(str(other.pid));self.ctl('stop');self.assertIsNone(other.poll())
            finally:other.terminate()
        (self.k/'ztplus/core.sum').write_text('0'*64);self.ctl('start',False)
        self.assertFalse(self.ctl('status')['running'])

    def test_core_switch_and_rollback(self):
        self.install();app=self.k/'ztplus';original=(app/'ztplus-one').read_bytes()
        candidate=app/'candidate';candidate.write_bytes(original+b'\x00')
        self.ctl('core-update:'+'0'*64,False);self.assertEqual((app/'ztplus-one').read_bytes(),original)
        self.ctl('core-update:'+hashlib.sha256(candidate.read_bytes()).hexdigest())
        self.assertNotEqual((app/'ztplus-one').read_bytes(),original)
        self.ctl('core-rollback');self.assertEqual((app/'ztplus-one').read_bytes(),original)


if __name__=='__main__':unittest.main(verbosity=2)
