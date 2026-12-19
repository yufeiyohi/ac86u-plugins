"""Exercise the actual ARM64 node under QEMU in a disposable, offline network namespace."""
import errno
import http.client
import json
import os
from pathlib import Path
import re
import resource
import signal
import socket
import subprocess as sp
import sys
import tempfile
import time


def cmd(*args):
    return sp.check_output(args, text=True, timeout=15).strip()


def api(addr, port):
    c = http.client.HTTPConnection(addr, port, timeout=3)
    try:
        c.request('GET', '/status')
        return c.getresponse().status
    finally:
        c.close()


def test_port(binary, requested):
    with tempfile.TemporaryDirectory(prefix='zt-listen-') as td:
        home = Path(td)
        trace = home / 'startup.trace'
        # An IP allowlist must not turn remote management back on in this build.
        settings = {'portMappingEnabled': False, 'allowTcpFallbackRelay': False,
                    'allowManagementFrom': ['192.0.2.0/24', '2001:db8::/64']}
        (home / 'local.conf').write_text(json.dumps({'settings': settings}))
        qemu = [os.getenv('QEMU', 'qemu-aarch64-static'), '-cpu', 'cortex-a53', '-r', '4.1.27']
        p = sp.Popen(['strace', '-f', '-yy', '-e', 'trace=bind,listen', '-o', trace,
                      *qemu, binary / 'zerotier-one', '-U', f'-p{requested}', td],
                     start_new_session=True, stdin=sp.DEVNULL, stdout=sp.DEVNULL)
        try:
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if p.poll() is not None:
                    raise RuntimeError(f'node exited early ({p.returncode})')
                try:
                    port = int((home / 'zerotier-one.port').read_text())
                    if api('127.0.0.1', port) == api('::1', port) == 401:
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.25)
            else:
                raise RuntimeError('missing loopback API or incorrect authentication response')
            assert 0 < port <= 65535 and (not requested or port == requested)
            assert ' 1.16.2 ' in cmd(*qemu, binary / 'zerotier-cli', '-D' + td, 'info')
            unexpected = []
            for addr in ('192.0.2.1', '2001:db8::1'):
                try:
                    with socket.create_connection((addr, port), timeout=2):
                        unexpected.append(addr)
                except OSError as ex:
                    if ex.errno != errno.ECONNREFUSED:
                        raise
            tcp = cmd('ss', '-Hnltn', 'sport', '=', f':{port}').splitlines()
            udp = cmd('ss', '-Hanu').splitlines()
            listeners = {line.split()[3] for line in tcp}
            trace_listens = [s for s in trace.read_text().splitlines() if 'listen(' in s and '= 0' in s]
            nonlocal_listens = [s for s in trace_listens if not re.search(r'<TCP(?:v6)?:\[(?:127\.0\.0\.1|\[::1\]):\d+\]>', s)]
            assert trace_listens and not nonlocal_listens and not unexpected, (
                'TCP must be loopback only, including startup probes', nonlocal_listens[:5], unexpected, listeners)
            assert listeners == {f'127.0.0.1:{port}', f'[::1]:{port}'}, listeners
            # ss may include the device after the address, e.g. 192.0.2.1%ethA:9993.
            endpoints = [s.split()[3].rsplit(':', 1) for s in udp]
            for addr in ('192.0.2.1', '[2001:db8::1]'):
                ports = {int(n) for host, n in endpoints if host in (addr, addr + '%ethA')}
                assert port in ports and len(ports) >= 2, (addr, udp)
            print(f'PASS -p{requested}: TCP v4/v6 loopback only including startup; remote refused; '
                  'local auth + CLI OK; primary and secondary UDP on physical interface', flush=True)
        finally:
            if p.poll() is None:
                # Signal only this QEMU child, leaving strace to collect its exit status.
                children = Path(f'/proc/{p.pid}/task/{p.pid}/children').read_text().split()
                for child in children:
                    try:
                        os.kill(int(child), signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    p.wait(timeout=12)
                except sp.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                    raise
        assert p.returncode == 0, p.returncode


if __name__ == '__main__':
    if os.getpid() != 1 or os.getuid() != 0 or not __debug__ or len(sys.argv) != 2:
        sys.exit('Use unshare -mnfp --kill-child --mount-proc python3 -B test_bind.py /absolute/bin/dir')
    if [e['ifname'] for e in json.loads(cmd('ip', '-j', 'link'))] != ['lo']:
        sys.exit('Refusing to run outside a fresh network namespace')
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_STACK, (2097152, 2097152))
    cmd('ip', 'link', 'set', 'lo', 'up')
    cmd('ip', 'link', 'add', 'ethA', 'type', 'veth', 'peer', 'name', 'ethB')
    cmd('ip', 'link', 'set', 'ethA', 'up')
    cmd('ip', 'link', 'set', 'ethB', 'up')
    cmd('ip', 'addr', 'add', '192.0.2.1/24', 'dev', 'ethA')
    cmd('ip', '-6', 'addr', 'add', '2001:db8::1/64', 'dev', 'ethA', 'nodad')
    for requested in (9993, 0):
        test_port(Path(sys.argv[1]).resolve(), requested)
