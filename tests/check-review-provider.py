#!/usr/bin/env python3

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

RULES = """check-review-provider.py - a review-code swarm runs on the provider asked for,
and a provider that cannot run is an error, never a clean report.

the driven half runs every profile's own run-codex.js under node, with a stub
`codex` and a stub `claude` as the only providers on PATH and a planted HOME.
no real provider is ever called. it asserts:

  a finding a stub reviewer raises and the stub skeptics uphold reaches
  result.json, with provider "codex" and an empty failedLenses

  every `codex exec` call reads its prompt on stdin, pins the flags in FLAGS,
  and works in an existing directory outside the repository under review

  every prompt carries the WHOLE change, read from git by the runner: committed,
  uncommitted and untracked, with one copy of two identical hunks and a line
  naming the other. an untracked worktree or other repository in the checkout is
  left out and named: git adds it as a `Subproject commit` line, and fails when it
  has no commit. a diff.txt somebody left in the run directory is ignored,
  the planted git config that would reshape a diff is overridden, and the
  repository's own index is not written. the uncommitted edit keeps its file's
  size within a second of the commit: a copied index with a new timestamp hid
  it from git, and the file dropped out of the review. an agent once handed over a trimmed
  diff to save quota. a change of over 1000 lines arrives with every line, and
  runs at scale 3 although --scale 1 was passed

  result.json records the base, the merge base, the head and whether the tree
  was clean, which is what /unpause compares

  no change, or a --repo-root that is not the top of its checkout, exits 2

  every `codex exec` call sets the config that shuts a reviewer in: OpenAI as
  the provider, no approvals, no login shell, a sandbox that writes only the
  reviewer's own directory, and an environment of core variables with TMPDIR
  and TMPPREFIX in that directory. the stub has no sandbox, so this proves the
  arguments and never what Codex does with them. the model list is asked of
  OpenAI too

  a result.json that a reviewer replaced with a link is removed, not followed

  every object in every schema handed to Codex lists each of its properties in
  `required` and refuses extra ones. OpenAI's strict output format rejects a
  schema that does not, and every reviewer then fails

  every agent runs on the Codex model and effort of the tier workflow.js gave
  it. the expected tier of a reviewer is read out of workflow.js, and a skeptic
  is on `opus` for the planted high finding and on `sonnet` for the low one.
  driven once on skill-env.sh's own defaults, once with both tiers overridden
  in environment.json, and once with the override in a by_host block for the
  reviewed repository while the runner starts in another directory

  a model the login does not offer exits 3 and names the setting to change,
  before any agent when the login's model list lacks it, and by stopping the
  run when Codex refuses it later. an unreadable list does not stop a review.
  a setting that is not "<model> <effort>" exits 3 too

  a saved login wins: CODEX_API_KEY is removed from the child, because a key
  bills per token where the plan already covers the use. with no login the key
  comes from ~/.secrets, and it is never printed or logged, not even from a
  failure line: a 401 from OpenAI repeats the key it refused

  codex missing, logged out with no key, or without a working sandbox exits 3,
  names the fix, starts no reviewer and leaves no result.json. both the
  `check` form and a full run are driven

  every reviewer dying exits 1, prints the reason codex gave and removes an
  older result.json. before this
  the workflow returned "0 confirmed" for it, the same answer as a clean
  review

  a partial review exits 4. one reviewer dying, one skeptic of a panel dying, or
  a location whose skeptics all died, leaves a result.json with `complete` false that names what is
  missing and keeps the findings of the reviewers that lived

  a run directory inside the repository under review exits 2

  a SIGTERM, which is what stops a paused review, ends every codex child and
  the commands it started. so does an agent's time limit, driven on a copy of
  the runner with that limit shortened

  the stub `claude` is never called: Claude cannot stand in for Codex

the pinned half needs no node. review_provider defaults to codex in every
profile's skill-env.sh, and to claude on a machine with the Pi's marker file in
at least one profile, the one the Pi links to. the marker path is replaced in a
scratch copy, so the answer does not depend on the machine running this. a
configured `codex,claude` comes back unchanged. the
skills carry the provider text in PROSE, `[codex, claude]` included, and
mise/global.toml installs the CLI.

the roster comes from profile_discovery.discover("skills", "scripts"). zero
profiles is an error, and a missing artefact is reported against its profile.
without node the driven half is reported as not run, never as passed.
"""

SKILLS = os.path.join('.claude', 'skills')
SKILL_ENV = os.path.join('.claude', 'scripts', 'skill-env.sh')
TIERS = ('opus', 'sonnet')
PAIR = 'codex,claude'
HOST = 'forge.planted'
OVERRIDES = {'review_codex_opus': 'planted-strong xhigh', 'review_codex_sonnet': 'planted-light low'}
LENS_TIER = re.compile(r"\{ key: '([^']+)',\s+model: '([^']+)'")
PI_MARKER = '/etc/rpi-issue'
TIMEOUT = re.compile(r'^const AGENT_TIMEOUT_MS = .*$', re.M)
KEY = 'planted-key-value'
BEFORE = {'a.py': 'x = 1\n', 'b.py': 'top\ny = 1\nend\n', 'copy-1.txt': 'one\n', 'copy-2.txt': 'one\n'}
COMMITTED = {'a.py': 'x = "one"  # \u00e9 $(id) `id`\n', 'copy-1.txt': 'planted copy\n', 'copy-2.txt': 'planted copy\n'}
UNCOMMITTED = {'b.py': 'top\ny = 2\nend\n', 'not added.txt': 'never added to git\n'}
WHOLE_CHANGE = (
    'diff --git a/a.py b/a.py\n', '\n@@ -1 +1 @@\n-x = 1\n+x = "one"  # \u00e9 $(id) `id`\n',
    '\n@@ -1,3 +1,3 @@\n top\n-y = 1\n+y = 2\n end\n', '\n@@ -0,0 +1 @@\n+never added to git\n',
    '\n[IDENTICAL COPY: copy-2.txt has the same hunks as copy-1.txt]\n',
    'M\ta.py\nM\tb.py\nM\tcopy-1.txt\nM\tcopy-2.txt\nA\tnot added.txt\n')
HAND_WRITTEN = 'a payload somebody wrote by hand'
HOSTILE_GITCONFIG = '[color]\n\tui = always\n[diff]\n\tnoprefix = true\n\tcontext = 0\n\trenames = false\n'
FLAGS = ('--ephemeral', '--skip-git-repo-check', '--color never', '-s workspace-write', '--ignore-user-config', '--ignore-rules')
CLOSED_SANDBOX = ('sandbox_workspace_write={exclude_slash_tmp=true,exclude_tmpdir_env_var=true,'
                  'network_access=false,writable_roots=[]}')

STUB_CODEX = r"""#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
args = sys.argv[1:]
if args == ['--version']:
    sys.exit(0)
if args == ['login', 'status']:
    sys.exit(0 if os.environ.get('STUB_LOGIN') else 1)
if args[0] == 'sandbox':
    sys.exit(1 if os.environ.get('STUB_NO_SANDBOX') else 0)
if args[-2:] == ['debug', 'models']:
    offered = os.environ.get('STUB_MODELS') if 'model_provider="openai"' in args else 'a-model-of-another-provider'
    if offered == 'unreadable':
        sys.exit('planted: no such command')
    print(json.dumps({'models': [{'slug': slug, 'visibility': 'list'} for slug in offered.split(',')]}))
    sys.exit(0)
if os.environ.get('STUB_HANG'):
    grandchild = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    for pid in (os.getpid(), grandchild.pid):
        open(os.path.join(os.environ['STUB_LOG'], 'pid-%d' % pid), 'w').close()
    time.sleep(60)
prompt = sys.stdin.buffer.read().decode('utf-8')
lens = re.search(r'through the "([^"]+)" lens', prompt)
work = args[args.index('-C') + 1]
call = {'args': args, 'prompt': prompt, 'key': os.environ.get('CODEX_API_KEY'), 'work': os.path.realpath(work),
        'work_exists': os.path.isdir(work), 'lens': lens and lens.group(1), 'locations': re.findall(r'^Location: (\S+):\d+$', prompt, re.M),
        'model': args[args.index('-m') + 1], 'effort': args[args.index('--effort') + 1], 'schema': json.load(open(args[args.index('--output-schema') + 1]))}
record = os.path.join(os.environ['STUB_LOG'], 'codex-%d.json' % os.getpid())
with open(record + '.part', 'w') as handle:
    json.dump(call, handle)
os.rename(record + '.part', record)
if os.environ.get('STUB_LINK') and lens and lens.group(1) == 'security':
    os.symlink(os.environ['STUB_LINK'], os.path.join(call['work'], '..', '..', 'result.json'))
if call['model'] == os.environ.get('STUB_REFUSED'):
    print("ERROR: The '%s' model is not supported when using Codex with a ChatGPT account." % call['model'], file=sys.stderr)
    sys.exit(1)
dead = os.environ.get('STUB_DEAD')
if dead == 'one skeptic' and 'You are skeptic #1 ' in prompt or dead == 'skeptics' and not lens or lens and dead in ('all', lens.group(1)):
    print('planted failure, key %s' % os.environ.get('CODEX_API_KEY'), file=sys.stderr)
    sys.exit(1)
if lens:
    planted = {'correctness': ('a.py', 'high'), 'tests': ('b.py', 'low')}.get(lens.group(1))
    found = [{'file': planted[0], 'line': 1, 'severity': planted[1], 'category': 'c', 'summary': 'planted finding',
              'failure_scenario': 'f'}] if planted else []
    answer = {'findings': found}
else:
    answer = {'verdicts': [{'claim': int(n), 'real': True, 'reason': 'r'} for n in re.findall(r'^Claim (\d+) \(', prompt, re.M)]}
with open(args[args.index('-o') + 1], 'w') as handle:
    json.dump(answer, handle)
"""

STUB_CLAUDE = """#!/usr/bin/env python3
import os
open(os.path.join(os.environ['STUB_LOG'], 'claude-was-called'), 'w').close()
"""

PROSE = {
    'review-code/SKILL.md': (
        '`--provider <codex|claude|codex,claude>`', '`[codex]`', '`[codex, claude]`', 'skill-env.sh get review_provider',
        '**from inside the repository under review**', "`cd '<that repository>' &&` in front of both",
        'The answer is `codex`, `claude` or the pair `codex,claude`.', 'write only in its own scratch folder, and reach no network',
        'run-codex.js check', '`review_codex_opus`', '`review_codex_sonnet`', '**Never run Claude in its place**',
        '**It reads the change from git itself, so there is no diff to hand it.**', '**A big change goes in whole.**',
        '**Untracked files are part of the change.**', 'can raise the scale and never lower it',
        '| At most 150 changed lines and at most 5 files | `1` |', '| At most 1000 changed lines and at most 40 files | `2` |',
        '**Report `failedLenses` before any finding.**', '**A provider that failed did not review.**',
        '**An incomplete review is not a review.**', 'It does not satisfy `--review`, and nothing merges on it.',
        'wait for the limit to reset first',
        'Show a defect both raised once, naming both providers.', 'and never in a comment on the'),
    'fix-freeform/SKILL.md': (
        r'`--review [true\|false\|codex\|claude\|codex,claude]`', '`[codex]`', '`[codex, claude]`', 'run-codex.js check',
        'Never switch the review to Claude yourself', 'add `--provider <list>` when `--review` named one',
        'An incomplete review does not satisfy `--review` either'),
    'fix-linear/SKILL.md': (
        r'`--review [true\|false\|codex\|claude\|codex,claude]`', '`[codex]`', '`[codex, claude]`', 'run-codex.js check',
        'Never switch the review to Claude yourself', 'with `--provider <list>` when `--review` named one',
        'An incomplete review does not satisfy `--review` either'),
    'autopilot/SKILL.md': (
        'with `--provider <list>` when `--review` named one', 'plus `--provider <list>` when `--review` named one',
        '`review=in-flight:codex review <run dir>`', '**Never relaunch it on Claude unless the user asks**',
        '**Two providers in one `review-code` call count as one swarm**',
        '**An incomplete or failed review does not satisfy `--review`, and it blocks the apply and the merge.**',
        'A review that failed or came back incomplete has not reported.', 'already reported in full'),
    'autopilot/amend.md': ('`[codex]`', '`[codex, claude]`', 'with `--provider <list>` when one is named'),
    'pause/SKILL.md': ('**A Codex review is a background command, not a Workflow.**', 'its base, its merge base and its head SHA'),
    'unpause/SKILL.md': (
        'has both `complete` and `clean` true', '`git status --porcelain` prints nothing',
        '`head` is what `git rev-parse HEAD` prints and its `mergeBase` is what `git merge-base HEAD <its base>` prints',
        'Otherwise run `review-code --provider codex` again in full'),
}


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def read_bytes(path):
    with open(path, 'rb') as handle:
        return handle.read()


def write_all(root, files):
    for name, text in files.items():
        with open(os.path.join(root, name), 'w', encoding='utf-8') as handle:
            handle.write(text)


def wait_for_a_new_second():
    time.sleep(1.02 - time.time() % 1)


def plant_repo(path, origin, uncommitted, same_second, nested):
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 'p', 'GIT_AUTHOR_EMAIL': 'p@p',
           'GIT_COMMITTER_NAME': 'p', 'GIT_COMMITTER_EMAIL': 'p@p'}

    def git(*args):
        return subprocess.run(['git', '-C', path, *args], check=True, env=env, capture_output=True, text=True).stdout.strip()

    git('init', '-q')
    git('remote', 'add', 'origin', origin)
    if same_second:
        wait_for_a_new_second()
    write_all(path, BEFORE)
    git('add', *BEFORE)
    git('commit', '-qm', 'base')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    base = git('rev-parse', 'HEAD')
    write_all(path, COMMITTED)
    git('commit', '-qam', 'change')
    write_all(path, uncommitted)
    if same_second:
        wait_for_a_new_second()
    if nested:
        git('init', '-q', 'with-no-commit')
        git('worktree', 'add', '-q', '-b', 'other', 'a-worktree')
    return {'base': 'refs/remotes/origin/main', 'mergeBase': base, 'head': git('rev-parse', 'HEAD'), 'clean': not uncommitted}


def executable(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)
    os.chmod(path, 0o755)


def node_path():
    try:
        done = subprocess.run(['node', '-p', 'process.execPath'], capture_output=True, text=True)
    except OSError:
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def loose_objects(schema):
    if isinstance(schema, list):
        return [found for item in schema for found in loose_objects(item)]
    if not isinstance(schema, dict):
        return []
    found = loose_objects(list(schema.values()))
    if isinstance(schema.get('properties'), dict):
        missing = sorted(set(schema['properties']) - set(schema.get('required') or []))
        if missing or schema.get('additionalProperties') is not False:
            found.append(missing or 'additionalProperties')
    return found


class Run:
    def __init__(self, base, node, runner, form='review', codex=True, secrets=None, inside=False, settings=None,
                 origin='https://elsewhere.planted/a/b.git', cwd=None, link=False, uncommitted=UNCOMMITTED, repo_root='',
                 same_second=False, nested=False, **stub):
        runner_env = os.path.join(os.path.dirname(runner), '..', '..', 'scripts', 'skill-env.sh')
        self.repo = os.path.join(base, 'repo')
        self.dir = os.path.join(self.repo if inside else base, 'run')
        self.log = os.path.join(base, 'log')
        home, tools = os.path.join(base, 'home'), os.path.join(base, 'bin')
        for path in (self.repo, self.dir, self.log, home, tools):
            os.makedirs(path)
        self.against = plant_repo(self.repo, origin, uncommitted, same_second, nested)
        os.makedirs(os.path.join(self.repo, repo_root), exist_ok=True)
        self.index = read_bytes(os.path.join(self.repo, '.git', 'index'))
        write_all(home, {'.gitconfig': HOSTILE_GITCONFIG})
        os.symlink(node, os.path.join(tools, 'node'))
        os.symlink(sys.executable, os.path.join(tools, 'python3'))
        os.symlink(shutil.which('git'), os.path.join(tools, 'git'))
        executable(os.path.join(tools, 'claude'), STUB_CLAUDE)
        if codex:
            executable(os.path.join(tools, 'codex'), STUB_CODEX)
        if secrets:
            with open(os.path.join(home, '.secrets'), 'w', encoding='utf-8') as handle:
                handle.write(secrets)
        if settings:
            os.makedirs(os.path.join(home, '.claude'))
            with open(os.path.join(home, '.claude', 'environment.json'), 'w', encoding='utf-8') as handle:
                json.dump(settings, handle)
        self.victim = os.path.join(base, 'victim')
        with open(self.victim, 'w', encoding='utf-8') as handle:
            handle.write('untouched')
        if link:
            stub['STUB_LINK'] = self.victim
        env = {'HOME': home, 'PATH': tools, 'STUB_LOG': self.log, **stub}
        self.tiers = {tier: subprocess.run([sys.executable, runner_env, 'get', f'review_codex_{tier}'], capture_output=True,
                                           text=True, env=env, cwd=self.repo).stdout.split() for tier in TIERS}
        env.setdefault('STUB_MODELS', ','.join(value[0] for value in self.tiers.values() if value))
        write_all(self.dir, {'diff.txt': HAND_WRITTEN, 'files.txt': HAND_WRITTEN, 'result.json': '{"stale": true}'})
        args = ['check'] if form == 'check' else [
            self.dir, '--repo-root', os.path.join(self.repo, repo_root), '--default-branch', 'main', '--scale', '1']
        started = subprocess.Popen([node, runner] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   cwd=cwd or self.repo, env=env)
        if stub.get('STUB_HANG') == 'until stopped':
            self.stop_when_started(started)
        self.output, _ = started.communicate(timeout=120)
        self.status = started.returncode
        self.children = [int(name[4:]) for name in os.listdir(self.log) if name.startswith('pid-')]
        self.link_followed = read(self.victim) != 'untouched'
        self.index_changed = read_bytes(os.path.join(self.repo, '.git', 'index')) != self.index
        self.calls = [json.loads(read(os.path.join(self.log, name)))
                      for name in sorted(os.listdir(self.log)) if name.startswith('codex-') and name.endswith('.json')]
        self.claude = os.path.exists(os.path.join(self.log, 'claude-was-called'))
        result = os.path.join(self.dir, 'result.json')
        self.result = json.loads(read(result)) if os.path.exists(result) else None
        progress = os.path.join(self.dir, 'progress.log')
        self.progress = read(progress) if os.path.exists(progress) else ''

    def stop_when_started(self, started):
        deadline = time.time() + 30
        while len([name for name in os.listdir(self.log) if name.startswith('pid-')]) < 12 and time.time() < deadline:
            time.sleep(0.1)
        started.send_signal(signal.SIGTERM)


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def check_survivors(run, say, at_least):
    deadline = time.time() + 10
    while any(alive(pid) for pid in run.children) and time.time() < deadline:
        time.sleep(0.1)
    if len(run.children) < at_least or any(alive(pid) for pid in run.children):
        say(f'{len(run.children)} codex processes and commands started, and {sum(map(alive, run.children))} outlived the stop')


def check_tiers(run, say, lenses):
    seen = set()
    for call in run.calls:
        tier = lenses.get(call['lens']) if call['lens'] else ('opus' if 'a.py' in call['locations'] else 'sonnet')
        seen.add((bool(call['lens']), tier))
        if [call['model'], call['effort']] != run.tiers.get(tier):
            say(f'{call["lens"] or "a skeptic on " + str(call["locations"])} ran on {call["model"]} {call["effort"]}, '
                f'but workflow.js puts it on {tier}, which is {run.tiers.get(tier)}')
    if len(seen) != 4:
        say(f'the run did not put reviewers and skeptics on both tiers: {sorted(seen, key=str)}')


def check_calls(run, say):
    if not run.calls:
        say('no codex exec call was made')
    for call in run.calls:
        flags = ' '.join(call['args'])
        for flag in FLAGS:
            if flag not in flags:
                say(f'a codex exec call lacks {flag!r}: {flags}')
        if call['args'][:2] != ['exec', '-']:
            say(f'a codex call does not read its prompt on stdin: {flags}')
        for part in WHOLE_CHANGE:
            if part not in call['prompt']:
                say(f'a codex exec prompt does not carry {part!r}, which the repository holds')
        if HAND_WRITTEN in call['prompt'] or call['prompt'].count('+planted copy') != 1:
            say('a codex exec prompt carries a hand-written payload, or an identical copy twice')
        if not call['work_exists'] or (call['work'] + os.sep).startswith(run.repo + os.sep):
            say(f'a codex exec call works in {call["work"]}, which is missing or inside the reviewed repository')
        work = call['args'][call['args'].index('-C') + 1]
        temp = f'TMPDIR={json.dumps(work)},TMPPREFIX={json.dumps(os.path.join(work, "zsh"))}'
        config = [value for flag, value in zip(call['args'], call['args'][1:]) if flag == '-c']
        for pinned in ('model_provider="openai"', 'approval_policy="never"', 'allow_login_shell=false', CLOSED_SANDBOX,
                       f'shell_environment_policy={{inherit="core",set={{{temp}}}}}'):
            if pinned not in config:
                say(f'a codex exec call does not set {pinned}: {config}')
        for loose in loose_objects(call['schema']):
            say(f'a schema handed to codex is not strict: {loose}')


def short_limit(base, runner, limit):
    source = read(runner)
    if len(TIMEOUT.findall(source)) != 1:
        raise SystemExit(f'{runner} no longer sets AGENT_TIMEOUT_MS in one line')
    skill = os.path.dirname(runner)
    copy = os.path.join(base, 'claude', 'skills', 'review-code')
    shutil.copytree(skill, copy)
    shutil.copytree(os.path.join(skill, '..', '..', 'scripts'), os.path.join(base, 'claude', 'scripts'))
    executable(os.path.join(copy, 'run-codex.js'), TIMEOUT.sub(f'const AGENT_TIMEOUT_MS = {limit}', source))
    return os.path.join(copy, 'run-codex.js')


def drive(problems, profile, node, runner):
    lenses = dict(LENS_TIER.findall(read(os.path.join(os.path.dirname(runner), 'workflow.js'))))

    def case(name, limit=None, **options):
        with tempfile.TemporaryDirectory() as base:
            base = os.path.realpath(base)
            used = short_limit(base, runner, limit) if limit else runner
            run = Run(base, node, used, **options)
        say = lambda text: problems.append(f'{profile}: {name}: {text}')
        if run.claude:
            say('claude was called; it must never stand in for codex')
        return run, say

    def expect_status(run, say, status):
        if run.status != status:
            say(f'exit {run.status}, expected {status}: {run.output.strip()[:300]}')

    run, say = case('saved login', same_second=True, STUB_LOGIN='1', CODEX_API_KEY=KEY)
    expect_status(run, say, 0)
    check_calls(run, say)
    check_tiers(run, say, lenses)
    result = run.result or {}
    expected = {'provider': 'codex', 'failedLenses': [], 'complete': True, 'scale': 1, **run.against}
    if {key: result.get(key) for key in expected} != expected:
        say(f'result.json does not hold {expected}: {result}')
    if 'copy-2.txt has the same hunks as copy-1.txt' not in run.output:
        say(f'the collapsed copy is not named: {run.output.strip()[:300]}')
    if run.index_changed:
        say("the reviewed repository's index was written")
    if [(f['file'], f['line']) for f in result.get('confirmed') or []] != [('a.py', 1), ('b.py', 1)]:
        say(f'the planted findings did not reach result.json: {result.get("confirmed")!r}')
    if any(call['key'] for call in run.calls):
        say('CODEX_API_KEY reached codex although a saved login exists')

    run, say = case('key from ~/.secrets', secrets=f'export CODEX_API_KEY="{KEY}"\n')
    expect_status(run, say, 0)
    if not run.calls or any(call['key'] != KEY for call in run.calls):
        say('codex did not get the CODEX_API_KEY that ~/.secrets sets')
    if KEY in run.output + run.progress + json.dumps(run.result):
        say('the key was printed, logged or written to result.json')

    run, say = case('tiers overridden', settings=OVERRIDES, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if [' '.join(run.tiers[tier]) for tier in TIERS] != list(OVERRIDES.values()):
        say(f'environment.json does not override the tiers: {run.tiers}')
    check_tiers(run, say, lenses)

    run, say = case('tiers set for the reviewed repository only', settings={'by_host': {HOST: OVERRIDES}},
                    origin=f'https://{HOST}/a/b.git', cwd=os.path.dirname(REPO), STUB_LOGIN='1')
    expect_status(run, say, 0)
    if [' '.join(run.tiers[tier]) for tier in TIERS] != list(OVERRIDES.values()):
        say(f'the planted by_host block does not apply inside the repository: {run.tiers}')
    check_tiers(run, say, lenses)

    run, say = case('a reviewer plants a link', link=True, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if run.link_followed or (run.result or {}).get('provider') != 'codex':
        say(f'result.json was written through a planted link, or not written: {run.result!r}')

    run, say = case('model list unreadable', STUB_LOGIN='1', STUB_MODELS='unreadable')
    expect_status(run, say, 0)

    run, say = case('model refused mid-run', settings=OVERRIDES, STUB_LOGIN='1', STUB_REFUSED='planted-strong')
    expect_status(run, say, 3)
    if 'review_codex_opus' not in run.output or 'planted-strong' not in run.output:
        say(f'the message does not name the model and its setting: {run.output.strip()[:300]}')
    if run.result is not None:
        say('a result.json is left behind')

    unavailable = {
        'codex missing': ('mise install npm:@openai/codex', {'codex': False}),
        'logged out': ('codex login', {}),
        'no sandbox': ('bubblewrap', {'STUB_LOGIN': '1', 'STUB_NO_SANDBOX': '1'}),
        'model not offered': ('review_codex_sonnet', {'STUB_LOGIN': '1', 'settings': OVERRIDES, 'STUB_MODELS': 'planted-strong,other'}),
        'setting with no effort': ('review_codex_opus', {'STUB_LOGIN': '1', 'settings': {'review_codex_opus': 'planted-strong'}}),
    }
    for name, (remedy, options) in unavailable.items():
        for form in ('check', 'review'):
            run, say = case(f'{name}, {form}', form=form, **options)
            expect_status(run, say, 3)
            if remedy not in run.output:
                say(f'the message does not name {remedy!r}: {run.output.strip()[:300]}')
            if run.calls:
                say('a reviewer was started')
            if form == 'review' and run.result is not None:
                say('a result.json is left behind')

    run, say = case('ready, check', form='check', STUB_LOGIN='1')
    expect_status(run, say, 0)
    if 'codex is ready' not in run.output:
        say(f'check does not say codex is ready: {run.output.strip()[:300]}')

    run, say = case('every reviewer dies', STUB_LOGIN='1', STUB_DEAD='all')
    expect_status(run, say, 1)
    if run.result is not None:
        say('a result.json is left behind, which reads as a finished review')
    if 'planted failure' not in run.output:
        say(f'the output does not carry the reason codex gave: {run.output.strip()[:300]}')

    run, say = case('every reviewer dies on a key', secrets=f'export CODEX_API_KEY="{KEY}"\n', STUB_DEAD='all')
    expect_status(run, say, 1)
    if KEY in run.output + run.progress:
        say('a failure line from codex carried the key into the output or progress.log')

    run, say = case('a clean tree', uncommitted={}, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if (run.result or {}).get('clean') is not True:
        say(f'result.json does not record that the tree was clean: {run.result}')

    long = {'a.py': ''.join(f'line_{number} = "{"x" * 90}"\n' for number in range(1001))}
    run, say = case('a large change at --scale 1', uncommitted=long, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if (run.result or {}).get('scale') != 3 or len({call['lens'] for call in run.calls if call['lens']}) != 8:
        say(f'a change of over 1000 lines ran at scale {(run.result or {}).get("scale")}, not 3')
    if not run.calls or any(f'+{line}' not in call['prompt'] for call in run.calls for line in long['a.py'].splitlines()):
        say('a large change was trimmed')

    run, say = case('other repositories inside the checkout', nested=True, STUB_LOGIN='1')
    expect_status(run, say, 0)
    check_calls(run, say)
    if any('Subproject commit' in call['prompt'] for call in run.calls):
        say('another repository entered the review as a file')
    for name in ('a-worktree/', 'with-no-commit/'):
        if f'left out: {name}' not in run.output:
            say(f'{name} is not named as left out: {run.output.strip()[:300]}')

    run, say = case('nothing changed', uncommitted=BEFORE, STUB_LOGIN='1')
    expect_status(run, say, 2)

    run, say = case('a repo root inside the checkout', repo_root='.git/..', STUB_LOGIN='1')
    expect_status(run, say, 0)
    run, say = case('a directory of the checkout as the repo root', repo_root='folder', STUB_LOGIN='1')
    expect_status(run, say, 2)
    if run.calls:
        say('a reviewer was started')

    run, say = case('every skeptic dies', STUB_LOGIN='1', STUB_DEAD='skeptics')
    expect_status(run, say, 4)
    if (run.result or {}).get('complete') is not False or sorted((run.result or {}).get('unverified') or []) != ['a.py:1', 'b.py:1']:
        say(f'the partial result is not marked incomplete, or does not name its locations: {(run.result or {}).get("unverified")}')
    if 'INCOMPLETE' not in run.output or 'a.py:1' not in run.output:
        say(f'the output does not say the review is incomplete: {run.output.strip()[:300]}')

    run, say = case('one skeptic of each panel dies', STUB_LOGIN='1', STUB_DEAD='one skeptic')
    expect_status(run, say, 4)
    if (run.result or {}).get('complete') is not False or 'skeptics that died: 2' not in run.output:
        say(f'a panel that lost a skeptic passes for a whole one: {run.output.strip()[:300]}')

    run, say = case('one reviewer dies', STUB_LOGIN='1', STUB_DEAD='security')
    expect_status(run, say, 4)
    if (run.result or {}).get('failedLenses') != ['security'] or (run.result or {}).get('complete') is not False:
        say(f'the partial result does not name the dead reviewer, or is not marked incomplete: {run.result}')
    if [(f['file'], f['line']) for f in (run.result or {}).get('confirmed') or []] != [('a.py', 1), ('b.py', 1)]:
        say(f'the findings of the reviewers that lived were lost: {(run.result or {}).get("confirmed")!r}')

    run, say = case('stopped', STUB_LOGIN='1', STUB_HANG='until stopped')
    expect_status(run, say, 1)
    check_survivors(run, say, 12)

    run, say = case('timed out', limit='2000', STUB_LOGIN='1', STUB_HANG='until timed out')
    expect_status(run, say, 1)
    check_survivors(run, say, 2)

    run, say = case('run directory inside the repository', inside=True, STUB_LOGIN='1')
    expect_status(run, say, 2)
    if run.calls:
        say('a reviewer was started')


def provider_default(source, marker, configured=None):
    with tempfile.TemporaryDirectory() as base:
        if configured:
            os.makedirs(os.path.join(base, '.claude'))
            with open(os.path.join(base, '.claude', 'environment.json'), 'w', encoding='utf-8') as handle:
                json.dump({'review_provider': configured}, handle)
        planted = os.path.join(base, 'marker')
        if marker:
            open(planted, 'w').close()
        script = os.path.join(base, 'skill-env.py')
        with open(script, 'w', encoding='utf-8') as handle:
            handle.write(source.replace(PI_MARKER, planted))
        done = subprocess.run([sys.executable, script, 'get', 'review_provider'], capture_output=True, text=True,
                              cwd=base, env={**os.environ, 'HOME': base})
    return done.stdout.strip() or done.stderr.strip()


def check_defaults(problems, found):
    on_a_pi = []
    for profile in found:
        path = os.path.join(REPO, 'profiles', profile, SKILL_ENV)
        if not os.path.isfile(path):
            problems.append(f'{profile}: no skill-env.sh at {path}')
            continue
        source = read(path)
        answer = provider_default(source, marker=False)
        if answer != 'codex':
            problems.append(f'{profile}: review_provider defaults to {answer!r}, expected codex')
        pair = provider_default(source, marker=False, configured=PAIR)
        if pair != PAIR:
            problems.append(f'{profile}: a review_provider of {PAIR!r} comes back as {pair!r}')
        on_a_pi.append(provider_default(source, marker=True))
    if 'claude' not in on_a_pi:
        problems.append(f'no profile answers claude on a machine with {PI_MARKER}; the Pi has no codex on its PATH')


def check_prose(problems, profile):
    for name, needles in PROSE.items():
        path = os.path.join(REPO, 'profiles', profile, SKILLS, name)
        if not os.path.isfile(path):
            problems.append(f'{profile}: no {name} at {path}')
            continue
        text = re.sub(r'\s+', ' ', read(path))
        for needle in needles:
            if needle not in text:
                problems.append(f'{profile}: {name} no longer carries {needle!r}')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    found = discover('skills', 'scripts')
    if not found:
        print(f'0 problem(s): {vacuous("skills", "scripts")}')
        return 1

    problems = []
    if '"npm:@openai/codex"' not in read(os.path.join(REPO, 'mise', 'global.toml')):
        problems.append('mise/global.toml does not install npm:@openai/codex')
    check_defaults(problems, found)
    node = node_path()
    for profile in found:
        check_prose(problems, profile)
        runner = os.path.join(REPO, 'profiles', profile, SKILLS, 'review-code', 'run-codex.js')
        if not os.path.isfile(runner):
            problems.append(f'{profile}: no review-code/run-codex.js at {runner}')
            continue
        if not os.stat(runner).st_mode & stat.S_IXUSR:
            problems.append(f'{profile}: review-code/run-codex.js is not executable')
        if node:
            drive(problems, profile, node, runner)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1
    if not node:
        print(f'note: node is absent, so run-codex.js was NOT driven; the pins passed for {", ".join(found)}')
        return 0
    print(f'ok: run-codex.js driven and the provider pins hold in {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
