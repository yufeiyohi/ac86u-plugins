"""Never run in a shared netns. Use real kernel tables, no packets leave the namespace."""
import json
import os
import time
from pathlib import Path
import subprocess as sp
import unittest

fw=Path(__file__).resolve().with_name('firewall.sh')


def get(*argv):
    return sp.check_output(argv,text=True).strip()


class Rules(unittest.TestCase):
    def test_forward_and_nat_data_path(self):
        self.assertEqual(os.getpid(),1)
        self.assertEqual([d['ifname'] for d in json.loads(get('ip','-j','link'))],['lo'])
        self.assertEqual(get('sysctl','-n','net.ipv4.ip_forward'),'1','test namespace needs forwarding')
        nodes=[]
        args=['ztabcd0123','10.11.1.0/24','192.0.2.0/24']
        def peer(dev,subnet):
            p=sp.Popen(['unshare','-n','sleep','60']);nodes.append(p)
            for _ in range(100):
                if os.readlink(f'/proc/{p.pid}/ns/net')!=os.readlink('/proc/self/ns/net'):break
                time.sleep(.02)
            else:self.fail('peer netns startup timed out')
            ns=['nsenter','-t',str(p.pid),'-n','--']
            get('ip','link','add',dev,'type','veth','peer','name','edge')
            get('ip','link','set','edge','netns',str(p.pid))
            get('ip','addr','add',subnet+'.1/24','dev',dev);get('ip','link','set',dev,'up')
            get(*ns,'ip','addr','add',subnet+'.2/24','dev','edge');get(*ns,'ip','link','set','edge','up')
            return ns
        try:
            zt=peer(args[0],'10.11.1');lan=peer('br0','192.0.2')
            get(*zt,'ip','route','add',args[2],'via','10.11.1.1')
            get(*lan,'ip','route','add',args[1],'via','192.0.2.1')
            get('iptables','-P','FORWARD','DROP')
            def ping(ok):
                p=sp.run([*zt,'ping','-c','1','-W','1','192.0.2.2'],capture_output=True)
                self.assertEqual(p.returncode==0,ok,p.stdout)
            ping(False);get('sh',fw,'route',*args);ping(True)
            get(*lan,'ip','route','del',args[1]);ping(False)
            get('sh',fw,'nat',*args);ping(True)
            get('sh',fw,'clear');ping(False)
        finally:
            for node in nodes:node.terminate();node.wait()
            for name in [args[0],'br0']:sp.run(['ip','link','del',name],capture_output=True)
            get('iptables','-P','FORWARD','ACCEPT')

    def test_scoped_rules(self):
        self.assertEqual(os.getpid(),1)
        self.assertEqual([d['ifname'] for d in json.loads(get('ip','-j','link'))],['lo'])
        self.assertTrue(fw.exists(),'firewall helper missing')
        def apply(*args,ok=True):
            r=sp.run(['sh',fw,*args],capture_output=True,text=True)
            self.assertEqual(r.returncode==0,ok,r.stderr)
        def tables():return get('iptables','-S'),get('iptables','-t','nat','-S')
        get('iptables','-A','FORWARD','-i','br9','-j','DROP')
        before=tables()
        args=['ztabcd0123','10.11.1.0/24','192.0.2.0/24']
        apply('clear');apply('route',*args)
        route=tables();self.assertEqual(route[1],before[1]);self.assertIn('ZTP_FWD',route[0]);self.assertIn('ESTABLISHED',route[0])
        apply('route',*args);self.assertEqual(tables(),route)
        apply('nat',*args);f,n=tables();self.assertEqual(f,route[0]);self.assertIn('MASQUERADE',n)
        self.assertIn('-s 10.11.1.0/24',n); self.assertIn('-d 192.0.2.0/24',n);self.assertIn('-o br0',n)
        self.assertNotIn('-A INPUT',f);self.assertNotIn('-A OUTPUT',f)
        apply('clear');apply('clear');self.assertEqual(tables(),before)
        get('iptables','-N','ZTP_FWD');get('iptables','-A','ZTP_FWD','-j','DROP')
        other=tables();apply('route',*args,ok=False);self.assertEqual(tables(),other)


if __name__=='__main__':unittest.main(verbosity=2)
