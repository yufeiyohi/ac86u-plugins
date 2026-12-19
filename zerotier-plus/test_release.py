"""Check release gates without building binaries, credentials or GitHub writes."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parent / '.github/workflows/ztplus.yml'


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        plugin = self.root / 'zerotier-plus'
        plugin.mkdir()
        shutil.copyfile(HERE / 'release.sh', plugin / 'release.sh')
        self.version = plugin / 'version'
        self.version.write_text('1.2.3\n')
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        git = self.bin / 'git'
        git.write_text('#!/bin/sh\n[ "$*" = "rev-parse HEAD" ] || exit 1\n'
                       'printf "%s\\n" "$FAKE_HEAD"\n')
        git.chmod(0o755)

    def test_tag_before_build(self):
        cmd = ['sh', 'zerotier-plus/release.sh', '--tag']
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'ztplus-v1.2.3\n')
        for bad in ('', '1.2', '1.2.3+test', '1.2.3\nother=bad', '../1.2.3'):
            self.version.write_text(bad)
            self.assertNotEqual(subprocess.run(cmd, cwd=self.root, capture_output=True).returncode, 0)

    def workflow(self):
        self.assertTrue(WORKFLOW.is_file(), 'missing GitHub Actions workflow')
        return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)

    def test_event_and_version_gate(self):
        steps = self.workflow()['jobs']['build']['steps']
        script = next(s['run'] for s in steps if s.get('id') == 'meta')
        output = self.root / 'output'
        sha, moved = 'a' * 40, 'b' * 40
        for event, ref, head, allowed in [('pull_request', 'refs/pull/5/merge', moved, True),
                                        ('workflow_dispatch', 'refs/heads/main', moved, True),
                                        ('push', 'refs/tags/ztplus-v1.2.3', sha, True),
                                        ('push', 'refs/tags/ztplus-v1.2.3', moved, False),
                                        ('push', 'refs/tags/ztplus-v1.2.4', sha, False),
                                        ('push', 'refs/heads/ztplus-v1.2.3', sha, False)]:
            with self.subTest(ref=ref, head=head):
                output.write_text('')
                env = dict(PATH=f'{self.bin}:' + os.environ['PATH'], FAKE_HEAD=head,
                           GITHUB_SHA=sha, GITHUB_EVENT_NAME=event, GITHUB_REF=ref,
                           GITHUB_OUTPUT=str(output), GITHUB_RUN_ATTEMPT='1')
                result = subprocess.run(['bash', '-eo', 'pipefail', '-c', script], cwd=self.root,
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, allowed, result.stderr)
                if allowed:
                    self.assertIn('asset=ztplus_1.2.3_hnd.tar.gz', output.read_text().splitlines())
                    self.assertIn(f'source_sha={head}', output.read_text().splitlines())
                else:
                    self.assertEqual(output.read_text(), '')

    def test_tag_protection_fails_before_checkout(self):
        steps = self.workflow()['jobs']['build']['steps']
        gate = steps[0]
        self.assertIn('run', gate, 'tag protection must be checked before checkout')
        self.assertEqual(gate['env']['REF_PROTECTED'], '${{ github.ref_protected }}')
        for event in ('push', 'pull_request', 'workflow_dispatch'):
            for protected in ('true', 'false', ''):
                with self.subTest(event=event, protected=protected):
                    env = dict(PATH=os.environ['PATH'], GITHUB_EVENT_NAME=event,
                               GITHUB_REF='refs/tags/ztplus-v1.2.3', REF_PROTECTED=protected)
                    result = subprocess.run(['bash', '-eo', 'pipefail', '-c', gate['run']],
                                            cwd=self.root, env=env, capture_output=True, text=True)
                    allowed = event != 'push' or protected == 'true'
                    self.assertEqual(result.returncode == 0, allowed, result.stderr)
                    if not allowed:
                        self.assertIn('::error::', result.stdout)
                        self.assertIn('ztplus-v*', result.stdout)
                        self.assertIn('rulesets', result.stdout)

    def test_release_uses_tested_sha_and_rechecks_tag(self):
        # Inspect publishing statically: never execute publish code or gh, even mocked.
        build, publish = (self.workflow()['jobs'][job] for job in ('build', 'publish'))
        checkout = next(s for s in build['steps'] if s.get('uses', '').startswith('actions/checkout@'))
        self.assertEqual(checkout['with']['ref'], '${{ github.sha }}')
        self.assertEqual(checkout['with']['persist-credentials'], 'false')
        self.assertEqual(build['outputs']['source_sha'], '${{ steps.meta.outputs.source_sha }}')
        step = next(s for s in publish['steps'] if 'run' in s)
        self.assertEqual(step['env']['SOURCE_SHA'], '${{ needs.build.outputs.source_sha }}')
        script = step['run']
        self.assertIn('--target "$SOURCE_SHA"', script)
        notes = next(line for line in script.splitlines() if line.strip().startswith('notes='))
        self.assertIn('/tree/%s/zerotier-plus', notes)
        self.assertIn('"$SOURCE_SHA"', notes)
        self.assertNotIn('"$tag"', notes)
        self.assertIn('gh api "repos/$GH_REPO/commits/refs/tags/$tag" --jq .sha', script)
        self.assertIn('[[ "$remote_sha" != "$SOURCE_SHA" ]]', script)
        self.assertIn('::error::Tag $tag no longer points to tested commit $SOURCE_SHA', script)
        lines = [line.strip() for line in script.splitlines() if line.strip()]
        create = next(i for i, line in enumerate(lines) if line.startswith('gh release create '))
        verified = lines.index('(cd verify && sha256sum -c "$asset.sha256")')
        self.assertEqual(lines[create - 1], 'check_tag')
        self.assertEqual(lines[verified + 1], 'check_tag')
        self.assertIn('--verify-tag', lines[create])
        self.assertIn('refusing to overwrite it', script)
        self.assertIn('cmp "$asset" "verify/$asset"', script)
        self.assertIn('cmp "$asset.sha256" "verify/$asset.sha256"', script)

    def test_only_tags_can_publish(self):
        workflow = self.workflow()
        self.assertEqual(workflow['on']['push'], {'tags': ['ztplus-v*']})
        self.assertIn('pull_request', workflow['on'])
        self.assertNotIn('pull_request_target', workflow['on'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        build, publish = (workflow['jobs'][job] for job in ['build', 'publish'])
        self.assertNotIn('permissions', build)
        self.assertEqual(build['if'], "github.event_name != 'push' || github.event.created")
        self.assertEqual(publish['needs'], 'build')
        self.assertEqual(publish['permissions'], {'contents': 'write'})
        self.assertIn("github.event_name == 'push'", publish['if'])
        self.assertIn("github.repository == 'yufeiyohi/ac86u-plugins'", publish['if'])
        self.assertIn('github.event.created', publish['if'])
        self.assertIn("startsWith(github.ref, 'refs/tags/ztplus-v')", publish['if'])
        self.assertFalse(any(s.get('uses', '').startswith('actions/checkout@') for s in publish['steps']))
        for job in (build, publish):
            for step in job['steps']:
                if 'uses' in step:
                    self.assertRegex(step['uses'], r'^actions/[a-z-]+@[a-f0-9]{40}$')


if __name__ == '__main__':
    unittest.main(verbosity=2)
