"""Disposable two-node functional test. Use ONLY in unshare -mnfp --mount-proc (Linux)."""
import concurrent.futures, hashlib, json, os, resource, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path

if os.getpid() != 1 or os.getuid() != 0 or not __debug__:
    raise SystemExit('Use unshare -mnfp --kill-child --mount-proc python3 lab.py /absolute/bin/dir')
if [e['ifname'] for e in json.loads(sp.check_output(['ip','-j','link']))] != ['lo']:
    raise SystemExit('Refusing to run outside a fresh network namespace')
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_STACK,(2097152,2097152))
BIN=Path(sys.argv[1]).resolve()
Q=[os.environ.get('QEMU','qemu-aarch64-static'),'-cpu','cortex-a53','-r','4.1.27']
NW='ff0000ffff000000'
LEGACY=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
if LEGACY:
    if hashlib.sha256((LEGACY/'koolshare/bin/zerotier-one').read_bytes()).hexdigest()!='62f9a3273dd6e89dcaaf35c1a73f771759196f8357c1bc02484572fd990e0e99':
        raise SystemExit('legacy binary mismatch')

def cmd(*args,timeout=20):
    r=sp.run(args,capture_output=True,text=True,timeout=timeout)
    if r.returncode: raise RuntimeError(f'{args[0]} rc={r.returncode} stderr={r.stderr[:350]} stdout={r.stdout[:180]}')
    return r.stdout.strip()

def idtool(*args):return cmd(*Q,BIN/'zerotier-idtool',*args,timeout=90)

def eventually(check,timeout=20):
    until=time.monotonic()+timeout
    last='not ready'
    while time.monotonic()<until:
        try:
            val=check()
            if val: return val
        except (RuntimeError,IndexError,ValueError,KeyError) as exc: last=str(exc)
        time.sleep(0.5)
    raise RuntimeError(f'condition timed out: {last}')

def stop(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(10)
        except sp.TimeoutExpired:
            p.kill();p.wait();raise

class Node:
    def __init__(self,name,addr,ns):
        self.home=Path.cwd()/name;self.home.mkdir()
        self.ns=ns;self.addr=addr;self.proc=None
        self.current()
        if name=='B' and LEGACY:
            # Only map the dynamic loader and its libraries, not the fixture's /dev or data.
            sysroot=Path.cwd()/'arm64-loader'
            (sysroot/'koolshare').mkdir(parents=True)
            (sysroot/'koolshare/lib').symlink_to(LEGACY/'koolshare/lib',target_is_directory=True)
            self.q=Q+['-L',str(sysroot),'-E','LD_LIBRARY_PATH=/koolshare/lib']
            self.bin=LEGACY/'koolshare/bin';self.version='1.12.2'
        cmd(*self.q,self.bin/'zerotier-idtool','generate',self.home/'identity.secret',self.home/'identity.public',timeout=90)
        self.node=(self.home/'identity.public').read_text().split(':')[0]
        self.env=dict(os.environ,ZEROTIER_HOME=str(self.home))
        (self.home/'local.conf').write_text(json.dumps({'settings':{'portMappingEnabled':False,'allowTcpFallbackRelay':False}}))
    def current(self):
        self.q=Q;self.bin=BIN;self.version='1.16.2'
    def start(self):
        # Test inside a fresh network namespace, with no access to external networks.
        # Do not drop into the build host's zerotier-one account under a private temp dir.
        self.proc=sp.Popen([*self.ns,*self.q,self.bin/'zerotier-one','-U','-p9993',self.home],env=self.env,stdin=sp.DEVNULL,stdout=sp.DEVNULL)
        proc = self.proc
        def up():
            if proc.poll() is not None:raise SystemExit(f'node exited {proc.returncode}')
            status=self.cli('info')
            return status if status.startswith('200 info '+self.node+' '+self.version+' ') else None
        print(self.home.name, eventually(up),flush=True)
        assert (self.home/'zerotier-one.port').read_text().strip()=='9993'
    def cli(self,*args):return cmd(*self.ns,*self.q,self.bin/'zerotier-cli','-D'+str(self.home),*args,timeout=8)
    def stop(self):
        if self.proc:
            stop(self.proc)
            assert self.proc.returncode==0,self.proc.returncode
    def network(self):
        def tap():
            net=json.loads(self.cli('-j','listnetworks'))[0]
            if net['status']!='OK' or net['id']!=NW:return None
            dev=net['portDeviceName']
            info=json.loads(cmd(*self.ns,'ip','-j','-6','addr','show','dev',dev))[0]
            ip=net['assignedAddresses'][0].split('/')[0]
            if any(a['local']==ip and not a.get('tentative') for a in info['addr_info']):return dev,ip
        self.dev,self.ip=eventually(tap)
        print(self.home.name,'adhoc OK, TAP/IPv6 ready',self.dev,flush=True)
    def metrics(self):
        assert self.proc is not None
        ini=Path(f'/proc/{self.proc.pid}/status').read_text().splitlines()
        print(self.home.name,'QEMU host process only',*[s for s in ini if s.startswith(('VmRSS:','Threads:'))])
    def ping(self,peer):
        result=cmd(*self.ns,'ping','-6','-I',self.dev,'-c','3','-W','2',peer.ip,timeout=12)
        print(self.home.name,'->',peer.home.name,result.splitlines()[-2],flush=True)
        assert ' 0% packet loss' in result

def world(kind,node):
    config=json.loads(idtool('initmoon',node.home/'identity.public'))
    config['worldType']=kind
    config['roots'][0]['stableEndpoints']=[node.addr+'/9993']
    f=Path(kind+'.json');f.write_text(json.dumps(config))
    before=set(Path.cwd().glob('*.moon'))|set(Path.cwd().glob('*.planet'))
    idtool('genmoon',f)
    after=set(Path.cwd().glob('*.moon'))|set(Path.cwd().glob('*.planet'))
    return (after-before).pop()

def run():
    side=sp.Popen(['unshare','-n','sleep','300'])
    nodes=[]
    try:
        ns=['nsenter','-t',str(side.pid),'-n','--']
        eventually(lambda:os.readlink(f'/proc/{side.pid}/ns/net')!=os.readlink('/proc/self/ns/net'),3)
        cmd('ip','link','add','ethA','type','veth','peer','name','ethB')
        cmd('ip','link','set','ethB','netns',str(side.pid))
        for name,addr,space in [('A','10.238.7.1',[]),('B','10.238.7.2',ns)]:
            cmd(*space,'ip','link','set','lo','up')
            cmd(*space,'ip','addr','add',addr+'/24','dev','eth'+name)
            cmd(*space,'ip','link','set','eth'+name,'up')
            assert not cmd(*space,'ip','route','show','default')
            nodes.append(Node(name,addr,space))
        a,b=nodes
        planet=world('planet',a); moon=world('moon',b)
        for n in nodes:
            shutil.copy2(planet,n.home/'planet');(n.home/'moons.d').mkdir()
            shutil.copy2(moon,n.home/'moons.d'/moon.name)
            n.start()
            assert n.cli('join',NW).startswith('200 join')
        for n in nodes:n.network();n.metrics()
        assert b.node in a.cli('listmoons')
        print('PASS synthetic planet and moon loaded',flush=True)
        eventually(lambda:'ONLINE' in b.cli('info'),25)
        eventually(lambda:'1 received' in cmd('ping','-6','-I',a.dev,'-c','1','-W','1',b.ip),20)
        a.ping(b);b.ping(a)
        with concurrent.futures.ThreadPoolExecutor(3) as ex:
            replies=list(ex.map(lambda i:b.cli('info' if i%2 else 'listnetworks'),range(24)))
        assert all('200 ' in s and (b.node in s or NW in s) for s in replies)
        print('PASS 24 concurrent-batch CLI requests, 3 workers',flush=True)
        b.stop()
        previous_ip=b.ip
        identity=(b.home/'identity.secret').read_bytes()
        b.current();b.start();b.network();b.metrics();eventually(lambda:'ONLINE' in b.cli('info'),25)
        assert b.ip==previous_ip and identity==(b.home/'identity.secret').read_bytes()
        eventually(lambda:'1 received' in cmd(*b.ns,'ping','-6','-I',b.dev,'-c','1','-W','1',a.ip),20)
        b.ping(a)
        print('PASS restart retained identity, network and tunnel',flush=True)
        for n in nodes:assert n.cli('leave',NW).startswith('200 leave')
    finally:
        for n in reversed(nodes):n.stop()
        stop(side)

with tempfile.TemporaryDirectory(prefix='ac86u-lab-') as d:
    prior=os.getcwd();os.chdir(d)
    try:run()
    finally:os.chdir(prior)
print('PASS clean exit')
