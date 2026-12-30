#!/usr/bin/env python3
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PYTHON_ADAPTER = 'github-api.sh'
BASH_ADAPTER = 'gitlab-api.sh'

HEAD = '0123456789abcdef0123456789abcdef01234567'

BAD_HEADS = (
    ('no head', []),
    ('an empty head', ['']),
    ('a short head', [HEAD[:7]]),
    ('a head with a trailing newline', [HEAD + '\n']),
)

OTHER_WRITES = ('cancel-auto-merge', 'rebase-mr')

SUCCESSES = (
    ('cancel-auto-merge', {'status': 'success'},
     {'iid': None, 'state': None, 'merge_when_pipeline_succeeds': None}),
    ('rebase-mr', {'rebase_in_progress': False}, {'rebase_in_progress': False}),
    ('rebase-mr', {'rebase_in_progress': True}, {'rebase_in_progress': True}),
)

REFUSALS = (
    {'message': 'refused'},
    {'error': 'refused'},
    {'unknown': 'refused'},
    {'message': 'refused', 'status': 'error', 'http_status': 406},
)

NOT_OBJECTS = ('<html>502 Bad Gateway</html>', '["refused"]')

RULES = """every merge call names the head commit that the run checked

A merge call with no expected head merges whatever the forge holds when the call
arrives: a later push by somebody else, or the old head just after a push. Both
forges accept the expected head and refuse on a difference, so each merge command
takes it as a required argument and sends it:

  github-api.sh  pr-merge        sha               in the REST body
  github-api.sh  pr-auto-merge   expectedHeadOid   in the GraphQL input
  gitlab-api.sh  merge-mr        sha               in the form body, for the
                                                   auto-merge form and for `now`

What is asserted, for each command as each profile ships it:

  the request holds the head it was given, in that field
      on pr-auto-merge the mutation must pass a declared variable as
      expectedHeadOid inside its input. a variable that the query never uses,
      or uses only in a comment, satisfies a stub and does nothing on the forge
  the argument after the head still sets the merge method, or `now`
  no head, an empty one, a short one, one with a trailing newline and the old
  argument order all exit non-zero, and no request is sent
  a refusal by the forge exits non-zero and prints an object with an error key
      merge-mr printed the error and exited 0, so a caller that read the exit
      status took a refused merge as done. it now treats every answer that is
      not a merge request as a refusal

gitlab-api.sh cancel-auto-merge and rebase-mr take no head. They are here for the
last rule, because they had the same fault and an auto-merge could stay armed:

  each exits 0 on the answer that GitLab documents as its success, and on nothing
  else, and prints its own fields. for a cancel that answer is a status of success
  with no merge request in it, so every field is null. for a rebase it is the
  rebase_in_progress key, true or false, and the value is printed as it came
  a refusal exits non-zero and prints an object with an error key
      GitLab refuses with the key message, or with the key error for an expired
      token. it answers a cancel with nothing armed as HTTP 201 and a status of
      error, so the HTTP status is no evidence
  an answer that is not a JSON object exits non-zero

pr-checks is held to the same commit, because the run reads green from it before
the merge. Just after a push the forge can still answer with the head before it:

  a head that lacks the newest commit of the local branch, an amended one
  included, exits non-zero with an error that names both commits, and the checks
  of that head are never asked for
  the pushed head, a newer one, one this checkout has never seen, a branch that is
  not here, and a fork's branch, a deleted fork included, are listed as usual
  so is every head when the checkout's origin is another repository, a fork of this
  one included, or when git is not installed. an origin counts as this repository
  in its https and its ssh form, whatever the case of its letters, and with a slash
  after .git
  a partial clone does not fetch an unknown head to compare it. where git cannot
  switch off lazy fetching, that case is not driven

The adapters are driven, never read. github-api.sh is imported and urlopen is
stubbed, so the body is the one that would leave the machine. gitlab-api.sh runs
with a stub curl first on PATH and a planted ~/.secrets, under the bash on PATH
and under /bin/bash. The second is 3.2 on a Mac, where `now` used to expand an
empty array under `set -u` and stop before the request.

What no stub can show is how the forge answers. Both document status 409 for a sha
that differs, and the GraphQL schema describes no refusal. GitHub's auto-merge
record has no field for the head, so a later push is not compared again, and
merge.md tells the run to cancel when the head moves.

The profiles come from profile_discovery.discover("scripts"). A profile that ships
neither adapter is a named failure, and so is no profile at all."""

STUB_CURL = """#!/bin/sh
printf '%s\\n' "$@" > "$MERGE_HEAD_ARGV"
cat "$MERGE_HEAD_RESPONSE"
"""


def load_module(path):
    loader = importlib.machinery.SourceFileLoader('adapter_merge_head', path)
    spec = importlib.util.spec_from_loader('adapter_merge_head', loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def run_command(module, urlopen, command, args):
    printed = io.StringIO()
    status = 0
    with mock.patch.object(module.urllib.request, 'urlopen', urlopen), \
            contextlib.redirect_stdout(printed):
        try:
            module.COMMANDS[command]('stub-token', ['o', 'r', '7'] + args)
        except SystemExit as stop:
            status = stop.code
    return status, printed.getvalue()


def drive_python(module, command, args, refuse=False):
    requests = []

    def urlopen(request):
        body = json.loads(request.data) if request.data else None
        requests.append((request.get_method(), request.full_url, body))
        if request.get_method() == 'GET':
            return io.BytesIO(b'{"node_id": "PR_node"}')
        if request.full_url.endswith('/graphql'):
            if refuse:
                return io.BytesIO(b'{"errors": [{"message": "head moved"}]}')
            return io.BytesIO(b'{"data": {"enablePullRequestAutoMerge": '
                              b'{"pullRequest": {"number": 7}}}}')
        if refuse:
            raise urllib.error.HTTPError(request.full_url, 409, 'Conflict', {},
                                         io.BytesIO(b'{"message": "head moved"}'))
        return io.BytesIO(b'{"merged": true, "sha": "f00d"}')

    status, printed = run_command(module, urlopen, command, args)
    writes = [entry for entry in requests if entry[0] != 'GET']
    return status, printed, writes, requests


def expect_refused(label, status, printed):
    out = []
    if status in (0, None):
        out.append('%s: the forge refused and the command exited 0' % label)
    try:
        refusal = json.loads(printed)
    except ValueError:
        refusal = {}
    if not refusal.get('error'):
        out.append('%s: the forge refused and the command printed no error key: %r'
                   % (label, printed[:160]))
    return out


def expect_success(label, done, sent, expected):
    if done.returncode or sent is None:
        return ['%s: exited %d and sent %s on a success: %s'
                % (label, done.returncode,
                   'no request' if sent is None else 'a request',
                   done.stderr.strip()[:160])]
    try:
        printed = json.loads(done.stdout)
    except ValueError:
        printed = None
    if printed != expected:
        return ['%s: printed %r on a success, not %s'
                % (label, done.stdout[:160], json.dumps(expected))]
    return []


def rest_problems(body, method):
    out = []
    if body.get('sha') != HEAD:
        out.append('the request body holds sha %r, not the head it was given'
                   % body.get('sha'))
    if body.get('merge_method') != method:
        out.append('the request body holds merge_method %r, not %r'
                   % (body.get('merge_method'), method))
    return out


def graphql_problems(body, method):
    query = re.sub(r'#.*', '', body['query'])
    variables = body['variables']
    out = []
    call = re.search(r'enablePullRequestAutoMerge\(\s*input:\s*\{([^}]*)\}', query)
    passed = re.search(r'\bexpectedHeadOid:\s*\$(\w+)', call.group(1) if call else '')
    if not passed:
        out.append('the mutation passes no expectedHeadOid in its input')
    else:
        name = passed.group(1)
        if not re.search(r'\$%s:\s*GitObjectID\b' % name, query):
            out.append('the mutation does not declare $%s as a GitObjectID' % name)
        if variables.get(name) != HEAD:
            out.append('expectedHeadOid is %r, not the head it was given'
                       % variables.get(name))
    if variables.get('mergeMethod') != method.upper():
        out.append('mergeMethod is %r, not %r'
                   % (variables.get('mergeMethod'), method.upper()))
    return out


def git(where, *args):
    return subprocess.run(['git', '-C', where, '-c', 'user.name=t',
                           '-c', 'user.email=t@example.invalid', *args],
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          check=True).stdout.strip()


def drive_pr_checks(module, checkout, sha, branch, head_repo):
    urls = []
    pull = {'head': {'sha': sha, 'ref': branch, 'repo': head_repo},
            'base': {'repo': {'id': 1}}}

    def urlopen(request):
        urls.append(request.full_url)
        if '/pulls/' in request.full_url:
            return io.BytesIO(json.dumps(pull).encode())
        if '/check-runs' in request.full_url:
            return io.BytesIO(b'{"check_runs": [{"id": 1, "name": "build"}]}')
        return io.BytesIO(b'{"statuses": []}')

    started = os.getcwd()
    os.chdir(checkout)
    try:
        status, printed = run_command(module, urlopen, 'pr-checks', [])
    finally:
        os.chdir(started)
    return status, printed, urls


def pr_checks_problems(module):
    out = []
    ours, fork = {'id': 1}, {'id': 2}
    with tempfile.TemporaryDirectory() as scratch:
        full = os.path.join(scratch, 'full')
        os.mkdir(full)
        git(full, 'init', '-q')
        tree = git(full, 'mktree')
        old = git(full, 'commit-tree', tree, '-m', 'old')
        tip = git(full, 'commit-tree', tree, '-p', old, '-m', 'tip')
        newer = git(full, 'commit-tree', tree, '-p', tip, '-m', 'newer')
        amended = git(full, 'commit-tree', tree, '-p', old, '-m', 'amended')
        git(full, 'update-ref', 'refs/heads/topic', tip)
        git(full, 'remote', 'add', 'origin', 'https://github.com/o/r.git')
        by_ssh = os.path.join(scratch, 'by_ssh')
        git(scratch, 'clone', '-q', '--branch', 'topic', full, by_ssh)
        git(by_ssh, 'remote', 'set-url', 'origin', 'git@github.com:O/R.git')
        slashed = os.path.join(scratch, 'slashed')
        git(scratch, 'clone', '-q', '--branch', 'topic', full, slashed)
        git(slashed, 'remote', 'set-url', 'origin', 'https://github.com/o/r.git/')
        elsewhere = os.path.join(scratch, 'elsewhere')
        git(scratch, 'clone', '-q', '--branch', 'topic', full, elsewhere)
        git(elsewhere, 'remote', 'set-url', 'origin', 'https://github.com/someone/r.git')
        no_origin = os.path.join(scratch, 'no_origin')
        git(scratch, 'clone', '-q', '-o', 'source', '--branch', 'topic', full, no_origin)
        cases = [
            ('the pushed head', full, tip, 'topic', ours, True),
            ('the head before the push', full, old, 'topic', ours, False),
            ('the head that an amend replaces', full, amended, 'topic', ours, False),
            ('a newer head', full, newer, 'topic', ours, True),
            ('a head this checkout has never seen', full, HEAD, 'topic', ours, True),
            ('a branch this checkout does not have', full, old, 'elsewhere', ours, True),
            ('a fork', full, old, 'topic', fork, True),
            ('a fork that was deleted', full, old, 'topic', None, True),
            ('an old head and an ssh origin', by_ssh, old, 'topic', ours, False),
            ('an old head and a slash after .git', slashed, old, 'topic', ours, False),
            ('a checkout of a fork', elsewhere, old, 'topic', ours, True),
            ('a checkout with no origin', no_origin, old, 'topic', ours, True),
        ]
        if subprocess.run(['git', '--no-lazy-fetch', 'version'],
                          capture_output=True).returncode == 0:
            partial = os.path.join(scratch, 'partial')
            git(full, 'config', 'uploadpack.allowFilter', 'true')
            git(full, 'config', 'uploadpack.allowAnySHA1InWant', 'true')
            git(scratch, 'clone', '-q', '-o', 'source', '--filter=blob:none',
                '--branch', 'topic', 'file://' + full, partial)
            git(partial, 'remote', 'add', 'origin', 'https://github.com/o/r.git')
            cases.append(('a head a partial clone could fetch', partial, amended,
                          'topic', ours, True))
        for what, checkout, sha, branch, head_repo, listed in cases:
            status, printed, urls = drive_pr_checks(module, checkout, sha, branch, head_repo)
            label = 'pr-checks with %s' % what
            if listed:
                if status or '"name": "build"' not in printed:
                    out.append('%s: exited %r and printed %r, expected the checks'
                               % (label, status, printed[:160]))
                continue
            out += expect_refused(label, status, printed)
            if sha[:7] not in printed or tip[:7] not in printed:
                out.append('%s: the error does not name both commits: %r'
                           % (label, printed[:160]))
            if len(urls) != 1:
                out.append('%s: asked for the checks of that head' % label)
        with mock.patch.dict(os.environ, {'PATH': scratch}):
            status, printed, _ = drive_pr_checks(module, full, old, 'topic', ours)
        if status or '"name": "build"' not in printed:
            out.append('pr-checks with no git on PATH: exited %r and printed %r, expected '
                       'the checks' % (status, printed[:160]))
    return out


def check_python(path):
    module = load_module(path)
    failures = []
    for command, inspect_body in (('pr-merge', rest_problems),
                                  ('pr-auto-merge', graphql_problems)):
        for tail, method in (([], 'squash'), (['rebase'], 'rebase')):
            label = ' '.join([command, '<head>'] + tail)
            status, printed, writes, _ = drive_python(module, command, [HEAD] + tail)
            if status or len(writes) != 1:
                failures.append('%s: exited %r after %d write request(s), expected 0 '
                                'after 1' % (label, status, len(writes)))
                continue
            failures += ['%s: %s' % (label, problem)
                         for problem in inspect_body(writes[0][2], method)]

        for what, args in BAD_HEADS + (('the old argument order', ['squash']),):
            status, _, _, requests = drive_python(module, command, args)
            if status in (0, None) or requests:
                failures.append('%s with %s: exited %r after %d request(s), expected '
                                'a refusal before any request'
                                % (command, what, status, len(requests)))

        status, printed, _, _ = drive_python(module, command, [HEAD], refuse=True)
        failures += expect_refused(command, status, printed)
    return failures + pr_checks_problems(module)


def drive_bash(shell, path, command, args, response):
    with tempfile.TemporaryDirectory() as scratch:
        with open(os.path.join(scratch, '.secrets'), 'w') as handle:
            handle.write('export GITLAB_PERSONAL_ACCESS_TOKEN="stub-token"\n')
        binned = os.path.join(scratch, 'bin')
        os.makedirs(binned)
        stub = os.path.join(binned, 'curl')
        with open(stub, 'w') as handle:
            handle.write(STUB_CURL)
        os.chmod(stub, 0o755)
        canned = os.path.join(scratch, 'response.json')
        with open(canned, 'w') as handle:
            handle.write(response)
        argv = os.path.join(scratch, 'argv')

        environment = dict(os.environ)
        environment.update({
            'HOME': scratch,
            'PATH': binned + os.pathsep + environment.get('PATH', ''),
            'MERGE_HEAD_ARGV': argv,
            'MERGE_HEAD_RESPONSE': canned,
        })
        done = subprocess.run([shell, path, command, 'g%2Fp', '7'] + args,
                              env=environment, capture_output=True, text=True,
                              timeout=60)
        sent = None
        if os.path.exists(argv):
            with open(argv) as handle:
                sent = handle.read().splitlines()
        return done, sent


def check_bash(path):
    failures = []
    merged = json.dumps({'iid': 7, 'state': 'merged', 'sha': HEAD})
    armed = 'merge_when_pipeline_succeeds=true'
    for shell in ('bash', '/bin/bash'):
        if os.path.isabs(shell) and not os.path.exists(shell):
            continue
        for tail in ([], ['now']):
            label = '%s merge-mr <head> %s' % (shell, ' '.join(tail) or '(auto-merge)')
            done, sent = drive_bash(shell, path, 'merge-mr', [HEAD] + tail, merged)
            if done.returncode or sent is None:
                failures.append('%s: exited %d and sent %s: %s'
                                % (label, done.returncode,
                                   'no request' if sent is None else 'a request',
                                   done.stderr.strip()[:160]))
                continue
            fields = [value for flag, value in zip(sent, sent[1:])
                      if flag == '--data-urlencode']
            if 'sha=' + HEAD not in fields:
                failures.append('%s: the request holds %r, with no sha field for the '
                                'head it was given' % (label, fields))
            if (armed in fields) != (not tail):
                failures.append('%s: the request holds %r, the wrong auto-merge switch '
                                'for this form' % (label, fields))

        for what, args in BAD_HEADS + (('the old argument order', ['now']),):
            done, sent = drive_bash(shell, path, 'merge-mr', args, merged)
            if done.returncode == 0 or sent is not None:
                failures.append('%s merge-mr with %s: exited %d and sent %s, expected a '
                                'refusal before any request'
                                % (shell, what, done.returncode,
                                   'no request' if sent is None else 'a request'))

        for key in ('message', 'error', 'unknown'):
            done, _ = drive_bash(shell, path, 'merge-mr', [HEAD],
                                 json.dumps({key: 'head moved'}))
            failures += expect_refused('%s merge-mr, refused with the key %s' % (shell, key),
                                       done.returncode, done.stdout)

        for command, answer, expected in SUCCESSES:
            done, sent = drive_bash(shell, path, command, [], json.dumps(answer))
            failures += expect_success('%s %s, answered %s' % (shell, command, answer),
                                       done, sent, expected)

        for command in OTHER_WRITES:
            label = '%s %s' % (shell, command)
            for refusal in REFUSALS:
                done, _ = drive_bash(shell, path, command, [], json.dumps(refusal))
                failures += expect_refused('%s, answered %s' % (label, refusal),
                                           done.returncode, done.stdout)
            for body in NOT_OBJECTS:
                done, _ = drive_bash(shell, path, command, [], body)
                if done.returncode == 0:
                    failures.append('%s: exited 0 on the answer %s' % (label, body))
    return failures


RUNNERS = ((PYTHON_ADAPTER, check_python), (BASH_ADAPTER, check_bash))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('scripts')
    if not found:
        print(vacuous('scripts'))
        return 1

    print('every merge call names the head commit that the run checked, and pr-checks '
          'refuses an older one')
    print()
    broken = 0
    checked = 0
    for profile in found:
        scripts = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts')
        here = [(os.path.join(scripts, name), runner) for name, runner in RUNNERS
                if os.path.isfile(os.path.join(scripts, name))]
        if not here:
            broken += 1
            print('  fail — %s: ships its own .claude/scripts but neither %s nor %s'
                  % (profile, PYTHON_ADAPTER, BASH_ADAPTER))
        for path, runner in here:
            checked += 1
            failures = runner(path)
            broken += bool(failures)
            print('  %s — %s' % ('fail' if failures else 'ok  ',
                                 os.path.relpath(path, REPO)))
            for line in failures:
                print('      %s' % line)
    print()
    if broken:
        print('failed')
        return 1
    print('passed (%d adapter copies across %d discovered profile(s): %s)'
          % (checked, len(found), ', '.join(found)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
