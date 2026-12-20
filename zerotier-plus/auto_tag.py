"""Read-only release decision. Only the separate environment job creates a ref."""
import base64
import json
import os
import re
import subprocess

REPO = 'yufeiyohi/ac86u-plugins'
PREFIX = 'refs/tags/ztplus-v'
VERSION = re.compile(r'(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}')
PR_RUN_TITLE = re.compile(r'ztplus PR #([1-9][0-9]*) -> (\S+)')  # ztplus.yml run-name


def github(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/{path}'], timeout=30))


def read_version(get, sha):
    if not re.fullmatch('[0-9a-f]{40}', sha) or sha == '0' * 40:
        raise ValueError('Expected an existing commit SHA')
    data = get(f'contents/zerotier-plus/version?ref={sha}')
    if data['type'] != 'file' or data['encoding'] != 'base64':
        raise ValueError('Missing version file')
    raw = base64.b64decode(data['content'].replace('\n', ''), validate=True)
    version = raw.decode('ascii').removesuffix('\n')
    if not VERSION.fullmatch(version):
        raise ValueError('Expected a canonical X.Y.Z version')
    return version


def numbers(version):
    return tuple(map(int, version.split('.')))


def completed_successfully(item):
    return item.get('status') == 'completed' and item.get('conclusion') == 'success'


def unique_named(items, name):
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        return None
    matches = [item for item in items if item.get('name') == name]
    return matches[0] if len(matches) == 1 else None


def verified_build_attempt(get, run, head, number, base):
    run_id, attempt = run.get('id'), run.get('run_attempt')
    if type(run_id) is not int or run_id <= 0 or type(attempt) is not int or attempt <= 0:
        return False
    result = get(f'actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')
    jobs = result.get('jobs')
    if not isinstance(jobs, list) or result.get('total_count') != len(jobs):
        return False  # Cannot establish uniqueness from a partial list.
    build = unique_named(jobs, 'build')
    if (build is None or build.get('head_sha') != head
            or type(build.get('run_id')) is not int or build['run_id'] != run_id
            or type(build.get('run_attempt')) is not int or build['run_attempt'] != attempt
            or not completed_successfully(build)):
        return False
    # ztplus.yml names the required upload step from the PR event, not its title.
    upload = unique_named(build.get('steps'), f'Upload tested artifact for ztplus PR #{number} -> {base}')
    return upload is not None and completed_successfully(upload)


def successful_pr_build(get, number, head):
    result = get(f'actions/workflows/ztplus.yml/runs?event=pull_request&head_sha={head}&per_page=30')
    # Newest first. Never fall back to an older success past a run of this PR
    # or a run we cannot confidently attribute to a different PR.
    for run in result['workflow_runs']:
        if run.get('head_sha') != head or run.get('event') != 'pull_request':
            break
        title = run.get('display_title')
        marker = PR_RUN_TITLE.fullmatch(title) if isinstance(title, str) else None
        if not marker:
            break
        run_number, base = marker.groups()
        # GitHub may clear these links after merge and branch deletion.
        links = run.get('pull_requests', [])
        if not isinstance(links, list) or len(links) > 1:
            break
        if links:
            link, = links
            try:
                if (type(link['number']) is not int or str(link['number']) != run_number
                        or link['base']['ref'] != base or link['head']['sha'] != head):
                    break
            except (KeyError, TypeError):
                break
        if run_number == str(number):
            return (base == 'main' and completed_successfully(run)
                    and verified_build_attempt(get, run, head, number, 'main'))
        # With no structured link, a different-looking title alone is not
        # sufficient to skip a newer run: legacy workflows display PR titles.
        if not links and not (completed_successfully(run)
                              and verified_build_attempt(get, run, head, run_number, base)):
            break
    return False


def plan(before, after, get=github):
    old, new = read_version(get, before), read_version(get, after)
    if new == old:
        return ''
    if numbers(new) < numbers(old):
        raise ValueError('Refusing a version downgrade')

    prs = get(f'commits/{after}/pulls?per_page=100')
    merged = [pr for pr in prs if pr['merged_at'] and pr['merge_commit_sha'] == after
              and pr['base']['ref'] == 'main' and pr['base']['repo']['full_name'] == REPO]
    if len(merged) != 1:
        raise ValueError('Expected one merged PR for this main commit')
    pr, = merged
    number = pr.get('number')
    if type(number) is not int or number <= 0:
        raise ValueError('Invalid merged PR number')
    head = pr['head']['sha']
    if not re.fullmatch('[0-9a-f]{40}', head):
        raise ValueError('Invalid PR head')

    commit = get(f'git/commits/{after}')
    parents = commit.get('parents')
    if (commit.get('sha') != after or not isinstance(parents, list)
            or not all(isinstance(parent, dict) for parent in parents)
            or [parent.get('sha') for parent in parents] not in ([before], [before, head])):
        raise ValueError('Expected a single merged PR commit directly after the push base')
    if read_version(get, head) != new:
        raise ValueError('Merged PR head version does not match the version after the push')
    if not successful_pr_build(get, number, head):
        raise ValueError('No verified successful build for the merged PR; check CI before retrying')

    for ref in get('git/matching-refs/tags/ztplus-v'):
        version = ref['ref'].removeprefix(PREFIX)
        if version == new:
            if ref['object']['sha'] != after:
                raise ValueError('Tag already points elsewhere')
            return ''  # A retry must not re-trigger publishing.
        if VERSION.fullmatch(version) and numbers(version) > numbers(new):
            raise ValueError('A newer version has already been tagged')
    return f'ztplus-v{new}'


if __name__ == '__main__':
    print(plan(os.environ['BEFORE'], os.environ['GITHUB_SHA']))
