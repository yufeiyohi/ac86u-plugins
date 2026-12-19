"""Offline package contract, including the installer's HND layout checks."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CORE = HERE/'core'
VERSION = (HERE/'version').read_text().strip()
PACKAGE = HERE/f'dist/ztplus_{VERSION}_hnd.tar.gz'


class Package(unittest.TestCase):
    def test_layout(self):
        self.assertTrue(PACKAGE.is_file(), 'build the Koolcenter package first')
        with tarfile.open(PACKAGE) as tar:
            files = {m.name: m for m in tar}
            self.assertEqual(len(files), len(tar.getmembers()))
            def content(name):
                entry = tar.extractfile('ztplus/'+name)
                assert entry is not None
                return entry.read()
            for name, m in files.items():
                self.assertTrue(m.isfile() and name.startswith('ztplus/') and '..' not in name)
                self.assertNotRegex(name, r'identity\.|secret|\.moon|/planet|\.conf$|\.log$|\.pid$')
                self.assertEqual(m.mtime, 0)
            for name in ['install.sh', 'uninstall.sh', 'scripts/ztplus_config', 'init.d/S97ztplus.sh', 'init.d/N97ztplus.sh']:
                self.assertEqual(files['ztplus/'+name].mode, 0o755)
                subprocess.run(['sh', '-n'], input=content(name), check=True)
            self.assertEqual(content('.valid').strip(), b'hnd')
            self.assertIn(b'ZeroTier Plus', content('webs/Module_ztplus.asp'))
            self.assertTrue(content('res/icon-ztplus.png').startswith(b'\x89PNG'))
            self.assertEqual(content('version').strip(), VERSION.encode())
            self.assertIn(('v'+VERSION).encode(),content('webs/Module_ztplus.asp'))
            self.assertFalse(any(marker in content('app/ctl') for marker in (b'/root/', b'/home/', b'/.hermes/')),
                             'controller contains local build directory')
            self.assertTrue(CORE.is_dir(), 'R2 build inputs must live inside the plugin')
            core_hash = (CORE/'SHA256SUMS').read_text().split()[0]
            self.assertEqual(hashlib.sha256(content('app/ztplus-one')).hexdigest(), core_hash)
            self.assertEqual(content('app/core.sum').decode().strip(), core_hash)
            self.assertTrue(content('licenses/LICENSE-MPL.txt'))
            for name in ('build.sh', 'loopback.patch'):
                self.assertEqual(content('source/'+name), (CORE/name).read_bytes())
            self.assertEqual(content('source/ZeroTier.md'), (CORE/'README.md').read_bytes())
            for license_file in (CORE/'licenses').iterdir():
                if license_file.is_file() and not license_file.name.startswith('.'):
                    self.assertEqual(content('licenses/'+license_file.name), license_file.read_bytes())
            for f in ('app/ztplus-one', 'app/ctl'):
                self.assertEqual(content(f)[:4], b'\x7fELF')
                self.assertEqual(content(f)[18:20], b'\xb7\0')
            self.assertNotIn(b'ks_tar_install', content('install.sh'))
            self.assertNotIn(b'detect_package', content('install.sh'))

    def test_release_preview(self):
        script=HERE/'release.sh'
        self.assertTrue(script.is_file(), 'missing verified release helper')
        result=subprocess.run(['sh',str(script),'--check'],capture_output=True,text=True,check=True)
        self.assertIn('ztplus-v'+VERSION,result.stdout)
        self.assertIn(PACKAGE.name,result.stdout)
        self.assertIn(hashlib.sha256(PACKAGE.read_bytes()).hexdigest(),result.stdout)
        # Never publish without an explicit release request and notes.
        for args in ([],['--publish'],['--unknown']):
            self.assertNotEqual(subprocess.run(['sh',str(script),*args],capture_output=True).returncode,0)

    def test_repack_and_reject_changed_core(self):
        self.assertTrue((HERE/'package.py').exists(), 'missing deterministic packager')
        with tempfile.TemporaryDirectory() as d:
            core = Path(d)/'core'
            out = Path(d)/'check.tar.gz'
            core.write_bytes(b'wrong')
            command = [sys.executable, '-B', str(HERE/'package.py'), str(core), str(out)]
            r = subprocess.run(command, capture_output=True)
            self.assertIn(b'SHA256', r.stderr)
            self.assertFalse(out.exists())
            with tarfile.open(PACKAGE) as tar:
                entry = tar.extractfile('ztplus/app/ztplus-one')
                assert entry is not None
                core.write_bytes(entry.read())
            subprocess.run(command, check=True, capture_output=True)
            self.assertEqual(out.read_bytes(), PACKAGE.read_bytes())
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
