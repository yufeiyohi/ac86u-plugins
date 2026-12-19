"""Build a single self-contained Mac launcher. No network, credentials or vendor code."""
import hashlib
import ipaddress
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def build(replacements=None, *, values=None):
    env = os.environ if values is None else values
    login = env.get('ZT_ROUTER_USER', '')
    if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_.-]{0,31}', login):
        raise ValueError('set ZT_ROUTER_USER to the SSH username')
    router = ipaddress.IPv4Address(env.get('ZT_ROUTER_IP', ''))
    if not any(router in ipaddress.IPv4Network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')) or int(router) % 256 in (0, 255):
        raise ValueError('set ZT_ROUTER_IP to a private LAN host address (/24)')
    node = env.get('ZT_NODE_ID', '')
    if not re.fullmatch(r'[a-f0-9]{10}', node):
        raise ValueError('set ZT_NODE_ID to the 10 lowercase hex digits in identity.public')
    target = {'@LOGIN@': login, '@ROUTER@': str(router),
              '@LAN_PREFIX@': str(router).rsplit('.', 1)[0] + '.',
              '@NODE_DIGEST@': hashlib.md5(node.encode('ascii')).hexdigest()}

    def text(name):
        data=(ROOT/name).read_text(encoding='utf-8')
        for key, val in target.items():
            data = data.replace(key, val)
        for a,b in (replacements or {}).items():
            data=data.replace(a,b)
        return data
    base=text('service.sh')
    control=base+text('control.sh')
    status=text('status.sh')
    launcher=text('mac.in')
    for k,v in {'BASE':base,'CONTROL':control,'STATUS':status,'UI':text('ui.sed')}.items():
        assert v.endswith('\n')
        launcher=launcher.replace('@'+k+'@',v[:-1])
        launcher=launcher.replace('@'+k+'SUM@',hashlib.md5(v.encode()).hexdigest())
    return launcher

if __name__=='__main__':
    data=build().encode()
    out=ROOT/'ac86u-zt.sh'
    os.umask(0o077)
    with out.open('xb') as handle:
        handle.write(data)
    print(out.name, len(data), hashlib.sha256(data).hexdigest())
