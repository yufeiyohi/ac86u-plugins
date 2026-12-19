"""Offline checks for machine-specific launcher generation; never call SSH."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parent
TARGET = dict(ZT_ROUTER_USER='routeradmin', ZT_ROUTER_IP='10.8.0.1', ZT_NODE_ID='0001234567')


class TestLauncher(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ['build.py', 'service.sh', 'status.sh', 'control.sh', 'mac.in', 'ui.sed']:
            copyfile(ROOT / name, self.root / name)
        self.out = self.root / 'ac86u-zt.sh'

    def generate(self, values):
        return subprocess.run([sys.executable, '-B', 'build.py'], cwd=self.root,
                              env={'PATH': os.environ['PATH'], **values}, capture_output=True)

    def test_missing_target_fails_closed(self):
        self.assertNotEqual(self.generate({}).returncode, 0)
        self.assertFalse(self.out.exists())

    def test_untrusted_input_rejected(self):
        for name, bad in [('ZT_ROUTER_USER', '-oProxyCommand=x'), ('ZT_ROUTER_IP', '8.8.8.8'),
                          ('ZT_ROUTER_IP', '10.8.0.1;foo'), ('ZT_NODE_ID', 'abcdef1234\n')]:
            with self.subTest(field=name):
                self.assertNotEqual(self.generate({**TARGET, name: bad}).returncode, 0)
                self.assertFalse(self.out.exists())

    def test_binds_target_without_disclosing_node_id(self):
        self.assertEqual(self.generate(TARGET).returncode, 0)
        text = self.out.read_text()
        self.assertIn('routeradmin@10.8.0.1 ', text)
        self.assertIn("'10.8.0.'*' 10.8.0.1 1022'", text)
        self.assertIn('EXPECTED=' + hashlib.md5(TARGET['ZT_NODE_ID'].encode()).hexdigest(), text)
        self.assertNotIn(TARGET['ZT_NODE_ID'], text)
        self.assertNotRegex(text, r'@[A-Z_]+@')
        self.assertEqual(self.out.stat().st_mode & 0o077, 0)
        subprocess.run(['sh', '-n', self.out], check=True)

    def test_no_overwrite(self):
        self.out.write_text('preserve')
        self.assertNotEqual(self.generate(TARGET).returncode, 0)
        self.assertEqual(self.out.read_text(), 'preserve')


if __name__ == '__main__':
    unittest.main()
