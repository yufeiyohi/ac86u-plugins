"""Check packaging against a completed build. Never read device data."""
import hashlib
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parent
PREFIX = 'ac86u-zt-1.16.2-r2'


def check(binary):
    with tempfile.TemporaryDirectory() as name:
        out = Path(name) / 'test.tar.gz'
        args = [sys.executable, '-B', ROOT / 'package.py', binary, out]
        wrong = Path(name) / 'wrong-binary'
        wrong.write_bytes(b'not the R2 build')
        failure = sp.run([*args[:-2], wrong, out], capture_output=True)
        assert failure.returncode != 0 and b'SHA256' in failure.stderr and not out.exists()
        sp.run(args, check=True)
        with tarfile.open(out) as tar:
            items = {m.name: m for m in tar.getmembers()}
            assert len(items) == len(tar.getmembers())
            assert all(k.startswith(PREFIX + '/') and '..' not in Path(k).parts for k in items)
            links = {m.name: m.linkname for m in items.values() if m.issym()}
            assert links == {PREFIX + '/bin/zerotier-' + n: 'zerotier-one' for n in ('cli','idtool')}
            files = {m.name[len(PREFIX)+1:]: m for m in items.values() if m.isfile()}
            assert len(files) + len(links) == len(items)
            def get(path):
                stream = tar.extractfile(files[path])
                assert stream is not None
                return stream.read()
            assert files['bin/zerotier-one'].mode == 0o755
            assert get('bin/zerotier-one') == binary.read_bytes()
            assert get('source/loopback.patch') == (ROOT / 'loopback.patch').read_bytes()
            assert get('licenses/LICENSE-MPL.txt')
            assert not any(f.endswith(('.secret','.conf','.moon')) or 'identity.' in f for f in files)
            expected = {f: hashlib.sha256(get(f)).hexdigest() for f in files if f != 'SHA256SUMS'}
            actual = {line[66:]:line[:64] for line in get('SHA256SUMS').decode().splitlines()}
            assert expected == actual
        before = out.read_bytes()
        assert sp.run(args, capture_output=True).returncode != 0 and out.read_bytes() == before
        sp.run([*args[:-1], out.with_suffix('.copy')], check=True)
        assert out.with_suffix('.copy').read_bytes() == before
        print('PASS checksums, content, symlinks, reproducible archive and no overwrite')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Do not disable assertions')
    check(Path(sys.argv[1]).resolve())
