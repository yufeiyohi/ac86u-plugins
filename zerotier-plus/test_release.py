"""Check release gates without building binaries, credentials or GitHub writes."""
import base64
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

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

    def test_workflow_run_name_marks_pr_number_and_base(self):
        self.assertEqual(' '.join(self.workflow().get('run-name', '').split()),
                         "${{ github.event_name == 'pull_request' "
                         "&& format('ztplus PR #{0} -> {1}', github.event.pull_request.number, github.base_ref) "
                         "|| format('ZeroTier Plus {0} · {1}', github.event_name, github.ref_name) }}")

    def test_workflow_marks_required_upload_step_only_for_prs(self):
        build = self.workflow()['jobs']['build']
        self.assertEqual(build.get('name', 'build'), 'build')
        upload, = [s for s in build['steps'] if s.get('uses', '').startswith('actions/upload-artifact@')]
        self.assertEqual(' '.join(upload.get('name', '').split()),
                         "${{ github.event_name == 'pull_request' && format('Upload tested artifact for ztplus PR #{0} -> {1}', "
                         "github.event.pull_request.number, github.base_ref) || '' }}")
        self.assertNotIn('if', upload)
        self.assertNotIn('continue-on-error', upload)
        self.assertEqual(upload['with']['if-no-files-found'], 'error')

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
                        self.assertIn('deploy key', result.stdout.lower())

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


class AutoTag(unittest.TestCase):
    def setUp(self):
        self.before, self.after, self.head = ('a' * 40, 'b' * 40, 'c' * 40)
        self.pr = {'number': 42, 'merged_at': '2026-01-01T00:00:00Z', 'merge_commit_sha': self.after,
                   'base': {'ref': 'main', 'repo': {'full_name': 'yufeiyohi/ac86u-plugins'}},
                   'head': {'sha': self.head}}
        self.ci: dict = {'id': 900, 'run_attempt': 2, 'head_sha': self.head, 'event': 'pull_request',
                         'status': 'completed', 'conclusion': 'success',
                         'display_title': 'ztplus PR #42 -> main', 'pull_requests': []}
        self.runs = [self.ci]
        self.upload = {'name': 'Upload tested artifact for ztplus PR #42 -> main',
                       'status': 'completed', 'conclusion': 'success'}
        self.build = {'name': 'build', 'head_sha': self.head, 'run_id': 900, 'run_attempt': 2,
                      'status': 'completed', 'conclusion': 'success', 'steps': [self.upload]}
        self.commit = {'sha': self.after, 'parents': [{'sha': self.before}]}
        self.tags = []
        self.responses: dict = {
            f'commits/{self.after}/pulls?per_page=100': [self.pr],
            f'git/commits/{self.after}': self.commit,
            'git/matching-refs/tags/ztplus-v': self.tags,
        }
        self.jobs = self.set_jobs(self.ci, [self.build])

    def set_jobs(self, run, jobs):
        response = {'total_count': len(jobs), 'jobs': jobs}
        self.responses[f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100"] = response
        return response

    def plan(self, old='0.1.9', new='0.1.10', head_version=None):
        self.assertTrue((HERE / 'auto_tag.py').is_file(), 'missing read-only tag planner')
        import auto_tag
        query = f'actions/workflows/ztplus.yml/runs?event=pull_request&head_sha={self.head}'
        self.responses[f'{query}&per_page=30'] = {'workflow_runs': self.runs}
        if head_version is None:
            head_version = new
        for sha, version in [(self.before, old), (self.after, new), (self.head, head_version)]:
            self.responses[f'contents/zerotier-plus/version?ref={sha}'] = {
                'type': 'file', 'encoding': 'base64',
                'content': base64.b64encode((version + '\n').encode()).decode() + '\n'}
        return auto_tag.plan(self.before, self.after, self.responses.__getitem__)

    def test_numeric_version_bump(self):
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')
        self.assertEqual(self.plan('0.9.99', '1.0.0'), 'ztplus-v1.0.0')
        self.assertEqual(self.plan('0.1.9', '0.1.9'), '')
        for bad in ('0.1.8', '01.2.3', '1.0', '0.1.10\ntag=evil', '1.2.3\n', '1.2.3-rc'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.plan(new=bad)

    def test_only_successful_merged_pr(self):
        for obj, key, value in ((self.pr, 'merged_at', None), (self.pr, 'merge_commit_sha', self.before),
                                (self.pr['base'], 'ref', 'dev'), (self.ci, 'conclusion', 'failure'),
                                (self.ci, 'head_sha', self.before), (self.ci, 'event', 'push')):
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                self.plan()
        self.responses[f'commits/{self.after}/pulls?per_page=100'] = []
        with self.assertRaises(ValueError):
            self.plan()

    def test_single_parent_squash_and_two_parent_merge(self):
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')
        self.commit['parents'] = [{'sha': self.before}, {'sha': self.head}]
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')

    def test_batch_push_cannot_credit_earlier_bump_to_final_pr(self):
        # The last PR inherited the new version; the preceding merge in this push bumped it.
        self.commit['parents'] = [{'sha': 'd' * 40}, {'sha': self.head}]
        with self.assertRaises(ValueError):
            self.plan()

    def test_multi_commit_rebase_does_not_directly_follow_push_before(self):
        self.commit['parents'] = [{'sha': 'd' * 40}]
        with self.assertRaises(ValueError):
            self.plan()

    def test_final_pr_head_must_contain_the_released_version(self):
        self.commit['parents'] = [{'sha': self.before}, {'sha': self.head}]
        for version in ('0.1.9', '0.1.11', 'invalid'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.plan(head_version=version)

    def test_commit_response_must_match_after_and_pr_head(self):
        for fields in ({'sha': self.before}, {'parents': None}, {'parents': []},
                       {'parents': [{}, {'sha': self.head}]},
                       {'parents': [{'sha': self.before}, {'sha': 'd' * 40}]},
                       {'parents': [{'sha': self.before}, {'sha': self.head}, {'sha': 'd' * 40}]}):
            with self.subTest(fields=fields), patch.dict(self.commit, fields), self.assertRaises(ValueError):
                self.plan()

    def test_same_head_from_another_pr_is_not_evidence(self):
        self.ci['display_title'] = 'ztplus PR #43 -> main'
        with self.assertRaises(ValueError):
            self.plan()

    def test_same_head_against_dev_is_not_evidence(self):
        self.runs.insert(0, dict(self.ci, display_title='ztplus PR #42 -> dev'))
        with self.assertRaises(ValueError):
            self.plan()

    def test_exact_run_name_is_required_when_associations_are_empty(self):
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')
        for title in (None, 'Bump version', 'ztplus PR #42 -> main (bump)', 'ztplus PR #042 -> main'):
            with self.subTest(title=title), patch.dict(self.ci, {'display_title': title}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_legacy_build_with_matching_pr_title_is_rejected(self):
        self.upload['name'] = 'Run actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9'
        for links in ([], [self.pr]):
            with self.subTest(links=links), patch.dict(self.ci, {'pull_requests': links}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_run_must_be_completed_and_identify_the_attempt(self):
        for key, value in (('status', 'in_progress'), ('id', 0), ('id', '900'),
                           ('run_attempt', 0), ('run_attempt', True)):
            with self.subTest(key=key, value=value), patch.dict(self.ci, {key: value}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_build_job_must_match_selected_attempt_and_succeed(self):
        for key, value in (('name', 'publish'), ('head_sha', self.before), ('run_id', 901),
                           ('run_attempt', 1), ('status', 'in_progress'), ('conclusion', 'failure')):
            with self.subTest(key=key), patch.dict(self.build, {key: value}), self.assertRaises(ValueError):
                self.plan()

    def test_build_job_must_be_unique_and_job_list_complete(self):
        for jobs, count in (([], 0), ([self.build, dict(self.build, conclusion='failure')], 2),
                            ([self.build], 101)):
            with self.subTest(count=count), patch.dict(self.jobs, {'jobs': jobs, 'total_count': count}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_required_upload_step_must_match_the_pr_and_succeed(self):
        for key, value in (('name', 'Upload tested artifact for ztplus PR #43 -> main'),
                           ('name', 'Upload tested artifact for ztplus PR #42 -> dev'),
                           ('name', self.upload['name'] + ' extra'), ('status', 'in_progress'),
                           ('conclusion', 'skipped'), ('conclusion', 'failure')):
            with self.subTest(key=key, value=value), patch.dict(self.upload, {key: value}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_older_attempt_cannot_rescue_current_attempt(self):
        previous = dict(self.ci, run_attempt=1)
        self.set_jobs(previous, [dict(self.build, run_attempt=1, steps=[dict(self.upload)])])
        self.upload['conclusion'] = 'skipped'
        with self.assertRaises(ValueError):
            self.plan()

    def test_structured_associations_must_agree_with_marker(self):
        self.ci['pull_requests'] = [self.pr]
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')
        for key, bad in (('number', 43), ('base', {'ref': 'dev'}),
                         ('head', {'sha': self.before}), ('head', {})):
            association = dict(self.pr, **{key: bad})
            with self.subTest(key=key, bad=bad), patch.dict(self.ci, {'pull_requests': [association]}):
                with self.assertRaises(ValueError):
                    self.plan()
        self.ci['pull_requests'].append(dict(self.pr, number=43))
        with self.assertRaises(ValueError):
            self.plan()

    def test_newer_structurally_linked_unrelated_run_does_not_block(self):
        self.runs.insert(0, dict(self.ci, id=901, display_title='ztplus PR #43 -> main', conclusion='failure',
                                 pull_requests=[dict(self.pr, number=43)]))
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')

    def test_newer_unlinked_run_with_verified_unrelated_build_does_not_block(self):
        other = dict(self.ci, id=901, display_title='ztplus PR #43 -> main')
        self.runs.insert(0, other)
        self.set_jobs(other, [dict(self.build, run_id=901, steps=[dict(
            self.upload, name='Upload tested artifact for ztplus PR #43 -> main')])])
        self.assertEqual(self.plan(), 'ztplus-v0.1.10')

    def test_newer_legacy_run_blocks_older_success_regardless_of_title(self):
        newer = dict(self.ci, id=901)
        self.runs.insert(0, newer)
        self.set_jobs(newer, [dict(self.build, run_id=901, steps=[])])
        for title in (self.ci['display_title'], 'ztplus PR #43 -> main'):
            with self.subTest(title=title), patch.dict(newer, {'display_title': title}):
                with self.assertRaises(ValueError):
                    self.plan()

    def test_later_run_for_merged_pr_blocks_stale_success(self):
        for status, conclusion in (('completed', 'failure'), ('in_progress', None)):
            with self.subTest(status=status, conclusion=conclusion):
                self.runs[:] = [dict(self.ci, id=901, status=status, conclusion=conclusion), self.ci]
                with self.assertRaises(ValueError):
                    self.plan()

    def test_newer_ambiguous_run_blocks_older_success(self):
        for title, links in (('Bump version', []), ('ztplus PR #43 -> main', [self.pr])):
            with self.subTest(title=title):
                self.runs[:] = [dict(self.ci, display_title=title, pull_requests=links), self.ci]
                with self.assertRaises(ValueError):
                    self.plan()

    def test_cannot_retag_or_publish_older_version(self):
        self.tags.append({'ref': 'refs/tags/ztplus-v0.1.10', 'object': {'sha': self.after}})
        self.assertEqual(self.plan(), '')
        with self.assertRaises(ValueError):
            self.plan('0.1.7', '0.1.8')
        self.tags[0]['object']['sha'] = self.before
        with self.assertRaises(ValueError):
            self.plan()

    def test_auto_tag_environment_isolation(self):
        path = WORKFLOW.with_name('ztplus-auto-tag.yml')
        self.assertTrue(path.is_file(), 'missing main version bump workflow')
        wf = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(wf['on'], {'push': {'branches': ['main'], 'paths': ['zerotier-plus/version']}})
        self.assertEqual(wf['permissions'], {})
        plan, tag = (wf['jobs'][key] for key in ('plan', 'tag'))
        self.assertEqual(plan['permissions'], {'contents': 'read', 'actions': 'read', 'pull-requests': 'read'})
        self.assertNotIn('environment', plan)
        self.assertNotIn('secrets.', str(plan))
        self.assertIn("github.repository == 'yufeiyohi/ac86u-plugins'", plan['if'])
        self.assertIn('github.event.forced == false', plan['if'])
        self.assertEqual(plan['steps'][0]['with'], {'ref': '${{ github.sha }}', 'persist-credentials': 'false'})
        self.assertIn('.github/workflows/ztplus-auto-tag.yml',
                      yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)['on']['pull_request']['paths'])
        self.assertEqual(tag['needs'], 'plan')
        self.assertEqual(tag['environment'], 'ztplus-release')
        self.assertNotIn('permissions', tag)
        self.assertIn("needs.plan.outputs.tag != ''", tag['if'])
        step, = tag['steps']
        self.assertNotIn('uses', step)
        self.assertEqual(step['env'], {'TAG': '${{ needs.plan.outputs.tag }}',
                                      'DEPLOY_KEY': '${{ secrets.ZTPLUS_TAG_DEPLOY_KEY }}'})
        script = step['run']
        for required in ('StrictHostKeyChecking=yes', 'HostKeyAlgorithms=ssh-ed25519',
                         'UserKnownHostsFile=', 'github.com ssh-ed25519 ', 'IdentityFile=none',
                         'ssh-agent', 'ssh-add -', 'unset DEPLOY_KEY', 'git push --porcelain'):
            self.assertIn(required, script)
        self.assertNotRegex(script, r'--force|--mirror|--delete|ssh-keyscan|\$\{\{|git checkout|git switch')


class DeployKeyTag(unittest.TestCase):
    """Run the real tag step against a bare file remote. No network or user keys."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.remote = self.root / 'origin.git'
        self.repo = 'yufeiyohi/ac86u-plugins'
        self.tag = 'ztplus-v0.1.4'
        self.ref = 'refs/tags/' + self.tag
        self.env = dict(PATH='/usr/bin:/bin', HOME=tmp.name, RUNNER_TEMP=tmp.name, TMPDIR=tmp.name,
                        GITHUB_REPOSITORY=self.repo, GITHUB_STEP_SUMMARY=str(self.root / 'summary'),
                        GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='file', GIT_CONFIG_COUNT='1',
                        GIT_CONFIG_KEY_0=f'url.{self.remote.as_uri()}.insteadOf',
                        GIT_CONFIG_VALUE_0=f'git@github.com:{self.repo}.git')
        self.git('init', '-q', '-b', 'main')
        self.git('init', '-q', '--bare', str(self.remote))
        version = self.root / 'zerotier-plus/version'
        version.parent.mkdir()
        version.write_text('0.1.4\n')
        self.git('add', 'zerotier-plus/version')
        self.sha = self.commit('version bump')
        key = self.root / 'throwaway'
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)],
                       env=self.env, check=True, capture_output=True)
        self.key = key.read_text()
        wf = yaml.load(WORKFLOW.with_name('ztplus-auto-tag.yml').read_text(), Loader=yaml.BaseLoader)
        self.script = wf['jobs']['tag']['steps'][0]['run']

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, env=self.env, check=True,
                              text=True, capture_output=True).stdout.strip()

    def commit(self, message):
        self.git('-c', 'user.name=Test', '-c', 'user.email=ci@example.invalid',
                 'commit', '--allow-empty', '-q', '-m', message)
        self.git('push', '-q', str(self.remote), 'HEAD:refs/heads/main')
        return self.git('rev-parse', 'HEAD')

    def run_step(self, allowed, **changes):
        env = dict(self.env, DEPLOY_KEY=self.key, TAG=self.tag, GITHUB_SHA=self.sha)
        env.update(changes)
        result = subprocess.run(['bash', '-euo', 'pipefail', '-c', self.script], cwd=self.root,
                                env=env, capture_output=True, text=True, timeout=20)
        if self.key.strip() in result.stdout + result.stderr:
            self.fail('step exposed key material')
        self.assertEqual(result.returncode == 0, allowed, 'unexpected tag step exit status')
        self.assertEqual(list(self.root.glob('ztplus-tag.*')), [])

    def test_deploy_key_creates_only_the_expected_tag_once(self):
        self.run_step(True)
        self.assertEqual(self.git('ls-remote', '--tags', str(self.remote)), f'{self.sha}\t{self.ref}')
        self.assertIn(self.sha, (self.root / 'summary').read_text())
        self.run_step(False)

    def test_no_write_on_missing_key_invalid_input_or_stale_main(self):
        for changes in ({'DEPLOY_KEY': ''}, {'DEPLOY_KEY': 'invalid'}, {'TAG': 'ztplus-v0.1.04'},
                        {'TAG': 'ztplus-v0.1.5'}, {'GITHUB_SHA': 'HEAD'}):
            with self.subTest(field=next(iter(changes))):
                self.run_step(False, **changes)
        self.commit('main moved without changing version')
        self.run_step(False)
        self.assertEqual(self.git('ls-remote', '--tags', str(self.remote)), '')

    def test_conflicting_tag_is_preserved(self):
        self.git('push', '-q', str(self.remote), f'{self.sha}:{self.ref}')
        self.run_step(False, GITHUB_SHA=self.commit('another commit'))
        self.assertEqual(self.git('ls-remote', '--tags', str(self.remote)), f'{self.sha}\t{self.ref}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
