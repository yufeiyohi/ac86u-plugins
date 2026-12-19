"""Assemble the verified RT-AC86U build without walking any runtime directory."""
import gzip
import hashlib
import io
from pathlib import Path
import sys
import tarfile

SRC = Path(__file__).resolve().parent
BASE = SRC.parent if SRC.name == 'source' else SRC
PREFIX = 'ac86u-zt-1.16.2-r2/'
PROGRAM = 'bin/zerotier-one'
SOURCES = ('build.sh', 'verify.sh', 'loopback.patch', 'lab.py', 'test_bind.py',
           'package.py', 'test_package.py', 'SHA256SUMS')
LICENSES = ('GCC-COPYING.RUNTIME', 'GCC-COPYING3', 'LICENSE-MPL.txt', 'LICENSE.txt',
            'cpp-httplib-LICENSE', 'ext-http-parser-LICENSE-MIT', 'ext-libnatpmp-LICENSE',
            'ext-miniupnpc-LICENSE', 'ext-nlohmann-LICENSE.MIT',
            'ext-prometheus-cpp-lite-1.0-LICENSE', 'musl-COPYRIGHT')


def checksum(name, data):
    return f'{hashlib.sha256(data).hexdigest()}  {name}\n'


def pack(binary, dest):
    data = binary.read_bytes()
    if checksum(PROGRAM, data) != (SRC / 'SHA256SUMS').read_text('ascii'):
        raise SystemExit('SHA256 mismatch: refusing to label this binary as R2')
    files = {PROGRAM: data, 'README.md': (BASE / 'README.md').read_bytes()}
    for name in SOURCES:
        files['source/' + name] = (SRC / name).read_bytes()
    for name in LICENSES:
        files['licenses/' + name] = (BASE / 'licenses' / name).read_bytes()
    files['SHA256SUMS'] = ''.join(checksum(k, v) for k, v in sorted(files.items())).encode('ascii')
    with dest.open('xb') as raw, gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            for name, body in sorted(files.items()):
                member = tarfile.TarInfo(PREFIX + name)
                member.mode = 0o755 if name == PROGRAM else 0o644
                member.size = len(body)
                archive.addfile(member, io.BytesIO(body))
            for name in ('zerotier-cli', 'zerotier-idtool'):
                link = tarfile.TarInfo(PREFIX + 'bin/' + name)
                link.type = tarfile.SYMTYPE
                link.mode = 0o777
                link.linkname = 'zerotier-one'
                archive.addfile(link)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: python3 package.py path/to/zerotier-one new.tar.gz')
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
