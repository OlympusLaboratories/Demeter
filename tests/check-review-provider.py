#!/usr/bin/env python3

import importlib.util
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

from profile_discovery import discover, names, vacuous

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
  repository's own index is not written, or needed: a fresh clone can have none. the uncommitted edit keeps its file's
  size within a second of the commit: a copied index with a new timestamp hid
  it from git, and the file dropped out of the review. an agent once handed over a trimmed
  diff to save quota. a change of over 1000 lines arrives with every line, and
  runs at scale 3 although --scale 1 was passed

  result.json records the base, the merge base, the head and whether the tree
  was clean, and a resume keeps an answer only for the same four. a commit or a new file that lands
  while the diff is read exits 2: the runner once recorded that commit as
  reviewed. a second edit of a file that was changed already exits 2 as well, and
  `git status` prints the same line for it. so does an edit between the file list
  and the diff, and a file that lands during the last read of the diff. `--base` decides
  what is compared, the base a result.json recorded gives the same range again,
  and a base with no common commit is compared with directly. `main~0` counts
  from origin's main and `HEAD~0` from the checkout, as in the skill's Step 1

  nothing under the repository's .git is added, removed or rewritten, with a
  split index planted in it. the path of every planted repository holds an accent

  --branch reviews only what the author pushed, against `--base` when it is
  given, and the prompt names the branch, a quote and a $(...) in it included. a
  local edit or an untracked file in the review worktree exits 2 and is named:
  it stayed out of the diff, but reviewers opened it as the work of the author

  a submodule's new commit is in the payload, although the planted git config
  prints it as a log and ignores submodules

  a skeptic that leaves out its claims is asked again, twice at most, and a
  ballot still short after that exits 4, and the message says to start again: it is a
  finished answer, so a resume runs nobody and exits 4 once more

  no change, or a --repo-root that is not the top of its checkout, exits 2

  every `codex exec` call sets the config that shuts a reviewer in: OpenAI as
  the provider, no approvals, no login shell, one permission profile that writes
  only the reviewer's own directory and has no network, and an environment of
  core variables with TMPDIR and TMPPREFIX in that directory. the profile closes
  the planted secrets in the home folder, the Codex login wherever CODEX_HOME
  puts it, and the main checkout of a reviewed worktree. it leaves readable the
  repository, its shared .git and the installed tools, and no older sandbox
  setting is passed, because Codex then ignores the profile. on macOS it also
  closes a home-folder entry that does not exist yet. on any other system the
  profile lists the entries it denies, so a later one stays open, and this check
  does not cover it. the stub has no sandbox, so this proves the arguments and
  never what Codex does with them. the prompt gives `mktemp` a path under TMPDIR,
  because on macOS the bare form picks a folder the profile closes

  the model list and the sandbox probe read the user's own Codex settings, so
  each pins the addresses that get the login token. a planted `openai_base_url`
  got it from the first, and a planted `chatgpt_base_url` from the second

  Codex is told not to list the denied paths in the prompt. with that list in it,
  22 of 23 agents on one model read no file

  a run directory outside the home folder exits 2, because a reviewer of any
  repository can read it there. the scratch directories of a finished run are gone

  a sandbox that does not hide a file planted in the home folder exits 3 before
  any reviewer starts, the planted file is gone afterwards, and a repository
  that holds the home folder exits 2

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
  comes from ~/.secrets, and it is never printed, logged or left in the run
  directory, not even from a failure line: a 401 from OpenAI repeats the key it refused

  codex missing, logged out with no key, or without a working sandbox exits 3,
  names the fix, starts no reviewer and leaves no result.json. both the
  `check` form and a full run are driven

  codex is found in the mise shims folder when PATH does not list it. a shell
  that does not load mise once got "not installed" for a codex that was there

  a usage limit exits 5, with the words of Codex and the resume command, whether
  Codex tells it on stderr or in a turn.failed event. `resume <run dir>` then
  runs only the reviewers that had not finished, and the findings are those of a
  whole review. so it does after one dead reviewer and after a SIGTERM. a commit
  that lands in between makes every reviewer run again. the journal has a
  started and a result line for each reviewer, and ends with an `ended` line on
  each of these exits, which is how the Stop hook knows that a review is over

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
  the runner with that limit shortened. both end a codex that ignores SIGTERM, and
  the time limit does so with dash as /bin/sh, where it is installed. a
  model list that hangs is cut off, and a stop works while it hangs

  the stub `claude` is never called: Claude cannot stand in for Codex

the pinned half needs no node. review_provider defaults to codex in every
profile's skill-env.sh, and to claude on a machine with the Pi's marker file in
the copy that a profile reaches through a linked scripts folder, which is how
the Pi gets it. the marker path is replaced in a
scratch copy, so the answer does not depend on the machine running this. a
configured `codex,claude` comes back unchanged. the
skills carry the provider text in PROSE, `[codex, claude]` included, and
mise/global.toml installs the CLI.

every git command that review-code's Steps 0, 1, 1b and 4b print is taken from
the text, and runs in a planted repository under a clean git config and under a
hostile one. both must print the same thing, so no setting of the user reaches
the list or the diff that workflow.js validates. Step 4b's prints no context.

autopilot gives one label for a review by one provider and one for a pair, and
run-checklist.py and notify.py must read every run id in both.
check-checklist-gate.py drives when such an item is finished.

no skill says again that a Codex review cannot be watched, continued or
recorded like a Claude one. OLD_CAVEATS holds the sentences that said so, and
each was true only because nothing had been built.

the roster comes from profile_discovery.discover("skills", "scripts", "hooks").
zero profiles is an error, and a missing artefact is reported against its
profile. an absent node is a failure, because the driven half did not run.
"""

SKILLS = os.path.join('.claude', 'skills')
SKILL_ENV = os.path.join('.claude', 'scripts', 'skill-env.sh')
TIERS = ('opus', 'sonnet')
PAIR = 'codex,claude'
HOST = 'forge.planted'
OVERRIDES = {'review_codex_opus': 'planted-strong xhigh', 'review_codex_sonnet': 'planted-light low'}
LENS_TIER = re.compile(r"\{ key: '([^']+)',\s+model: '([^']+)'")
PI_MARKER = '/etc/rpi-issue'
RULE = re.compile(r'("(?:[^"\\]|\\.)*")="(\w+)"')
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
HOSTILE_GITCONFIG = ('[color]\n\tui = always\n[column]\n\tui = always\n[core]\n\tattributesFile = ~/planted-attributes\n'
                     '[status]\n\tshowUntrackedFiles = no\n[diff]\n\tsrcPrefix = before/\n\tdstPrefix = after/\n\texternal = false\n'
                     '\tcontext = 0\n\trenames = false\n\tsubmodule = log\n\tignoreSubmodules = all\n[diff "planted"]\n\ttextconv = echo converted\n')
HOSTILE_HOME = {'.gitconfig': HOSTILE_GITCONFIG, 'planted-attributes': '* diff=planted\n'}
FLAGS = ('--ephemeral', '--skip-git-repo-check', '--color never', '--ignore-user-config', '--ignore-rules')
OLDER_SANDBOX = ('-s', '--sandbox', 'sandbox_mode', 'sandbox_workspace_write')
SECRET_PLACES = ('.ssh/id', '.codex/auth.json', '.local/share/app/token', 'code/other/.env', '.cargo/credentials.toml',
                 '.local/share/uv/credentials/credentials.toml', '.claude/review-runs/another/diff.txt')
TOOL_PLACES = ('.local/share/mise/installs/node/bin/node', 'go/pkg/mod/m.go', '.cargo/bin/cargo', '.local/share/uv/tools/t/bin/t')
LATER_SECRETS = ('.a-later-secret', 'later/.env')
LATE_COMMIT = "'{git}' -C '{repo}' -c user.name=p -c user.email=p commit --allow-empty -qm later"
LATE_FILE = "echo later > '{repo}/late.txt'"
LATE_EDIT = "echo later >> '{repo}/b.py'"
LATE_CHANGE = "echo later >> '{repo}/a.py'"
HOSTILE_BRANCH = "review/it's-$(id)"
OLD_COMMIT, NEW_COMMIT = '1' * 40, '2' * 40

STUB_CODEX = r"""#!/usr/bin/env python3
import json, os, re, signal, subprocess, sys, time
args = sys.argv[1:]
def hang():
    if os.environ.get('STUB_DEAF'):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    grandchild = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    for pid in (os.getpid(), grandchild.pid):
        open(os.path.join(os.environ['STUB_LOG'], 'pid-%d' % pid), 'w').close()
    time.sleep(60)
if args == ['--version']:
    sys.exit(0)
if args == ['login', 'status']:
    sys.exit(0 if os.environ.get('STUB_LOGIN') else 1)
only_openai = {'model_provider="openai"', 'openai_base_url=""', 'chatgpt_base_url="https://chatgpt.com/backend-api/"'} <= set(args)
if args[0] == 'sandbox':
    with open(os.path.join(os.environ['STUB_LOG'], 'sandbox.json'), 'w') as handle:
        json.dump({'args': args, 'exist': [os.path.exists(path) for path in args[-2:]]}, handle)
    if os.environ.get('STUB_OPEN_SANDBOX'):
        command = args[args.index('--') + 1:]
        os.execvp(command[0], command)
    sys.exit(1 if os.environ.get('STUB_NO_SANDBOX') or not only_openai else 0)
if args[-2:] == ['debug', 'models']:
    if os.environ.get('STUB_SLOW_LIST'):
        hang()
    offered = os.environ.get('STUB_MODELS') if only_openai else 'a-model-of-another-provider'
    if offered == 'unreadable':
        sys.exit('planted: no such command')
    print(json.dumps({'models': [{'slug': slug, 'visibility': 'list'} for slug in offered.split(',')]}))
    sys.exit(0)
if os.environ.get('STUB_HANG'):
    hang()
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
    os.symlink(os.environ['STUB_LINK'], os.path.join(os.path.dirname(args[args.index('-o') + 1]), '..', 'result.json'))
if call['model'] == os.environ.get('STUB_REFUSED'):
    print("ERROR: The '%s' model is not supported when using Codex with a ChatGPT account." % call['model'], file=sys.stderr)
    sys.exit(1)
limit = "You've hit your usage limit. Try again at 3:15 PM."
if os.environ.get('STUB_LIMIT') == 'stderr' and not lens:
    sys.exit('ERROR: ' + limit)
if os.environ.get('STUB_LIMIT') == 'event' and not lens:
    print(json.dumps({'type': 'turn.failed', 'error': {'message': limit}}))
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
elif os.environ.get('STUB_SHORT') == 'always' or os.environ.get('STUB_SHORT') and 'This is ask ' not in prompt:
    answer = {'verdicts': []}
else:
    answer = {'verdicts': [{'claim': int(n), 'real': True, 'reason': 'r'} for n in re.findall(r'^Claim (\d+) \(', prompt, re.M)]}
with open(args[args.index('-o') + 1], 'w') as handle:
    json.dump(answer, handle)
"""

STUB_CLAUDE = """#!/usr/bin/env python3
import os
open(os.path.join(os.environ['STUB_LOG'], 'claude-was-called'), 'w').close()
"""

GIT_THAT_IS_OVERTAKEN = """#!/bin/sh
'{git}' "$@"
status=$?
for name in GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_INDEX_FILE; do unset $name; done
case " $* " in
  *' {after} '*)
    printf x >> "$STUB_LOG/reads"
    [ "$(cat "$STUB_LOG/reads")" = {turn} ] && ({late}) >/dev/null 2>&1 ;;
esac
exit $status
"""

PROSE = {
    'review-code/SKILL.md': (
        '`--provider <codex|claude|codex,claude>`', '`[codex]`', '`[codex, claude]`', 'skill-env.sh get review_provider',
        '**from inside the repository under review**', "`cd '<that repository>' &&` in front of both",
        'The answer is `codex`, `claude` or the pair `codex,claude`.', 'write only in its own scratch folder, and reach no network',
        'It cannot read the rest of your home folder', 'mkdir -p ~/.claude/review-runs && mktemp -d ~/.claude/review-runs/wf_codex-XXXXXX',
        "Write each `'` inside a value as `'\\''`: git accepts one in a branch name", "In Incoming mode, add `--branch '<NAME>'`",
        '**With `codex,claude`, give Claude the change that Codex read.**', 'is asked again, at most twice',
        'read `<run dir>/files.txt` and `<run dir>/diff.txt`, and pass their whole text', 'launch both in this turn, Codex first',
        'With `--base` too, the review is Incoming, against that base', '(no changed file and no untracked file)',
        'A base that starts with `HEAD` goes straight to the retry', 'If it prints anything, stop and name those files.',
        'run-codex.js check', '`review_codex_opus`', '`review_codex_sonnet`', '**Never run Claude in its place**',
        '**It reads the change from git itself, so there is no diff to hand it.**', '**A big change goes in whole.**',
        '**Untracked files are part of the change.**', 'can raise the scale and never lower it',
        '| At most 150 changed lines and at most 5 files | `1` |', '| At most 1000 changed lines and at most 40 files | `2` |',
        '**Report `failedLenses` before any finding.**', '**A provider that failed did not review.**',
        '**An incomplete review is not a review.**', 'It does not satisfy `--review`, and nothing merges on it.',
        '~/.claude/skills/review-code/run-codex.js resume \'<run dir>\'', '**A review that ended early continues. It does not start again.**',
        '| `5` | Codex reached a usage limit, and the review stopped there.', 'Continue it with `/workflow-resume <run id>`', '**With `shortVotes` above 0, start it again in full instead**',
        'For Codex it is the name of the run directory.', 'wait for the limit to reset first',
        'Show a defect both raised once, naming both providers.', 'and never in a comment on the'),
    'fix-freeform/SKILL.md': (
        r'`--review [true\|false\|codex\|claude\|codex,claude]`', '`[codex]`', '`[codex, claude]`', 'run-codex.js check',
        'Never switch the review to Claude yourself', 'add `--provider <list>` when `--review` named one',
        'with a `wf_…` run ID for each provider', 'An incomplete review does not satisfy `--review` either: continue it'),
    'fix-linear/SKILL.md': (
        r'`--review [true\|false\|codex\|claude\|codex,claude]`', '`[codex]`', '`[codex, claude]`', 'run-codex.js check',
        'Never switch the review to Claude yourself', 'with `--provider <list>` when `--review` named one',
        'with a `wf_…` run ID for each provider', 'An incomplete review does not satisfy `--review` either: continue it'),
    'autopilot/SKILL.md': (
        'with `--provider <list>` when `--review` named one', 'plus `--provider <list>` when `--review` named one',
        '`review=in-flight:workflow <wf_codex id> and workflow <wf id>`', 'exit `5` from `run-codex.js`',
        'then continue the review with `/workflow-resume <run id>`', 'With `shortVotes` above 0, start it again in full instead', '**When a usage limit caused it, pause per Step 0c**', '**Never relaunch it on Claude unless the user asks**',
        '**Two providers in one `review-code` call count as one swarm**',
        '**An incomplete or failed review does not satisfy `--review`, and it blocks the apply and the merge.**',
        'A review that failed or came back incomplete has not reported.', 'already reported in full'),
    'autopilot/amend.md': ('`[codex]`', '`[codex, claude]`', 'with `--provider <list>` when one is named'),
    'pause/SKILL.md': ('**A Codex review is recorded by its run id alone.** `TaskStop` it like the others.',),
    'unpause/SKILL.md': ('**A Codex review is restored the same way.** Hand over its `wf_codex-…` id.',
                         '**Never report from the `result.json` a pause left behind**'),
    'workflow-resume/SKILL.md': ('A `wf_codex-…` id is a Codex review', "~/.claude/skills/review-code/run-codex.js resume '<run dir>'",
                                 'its run directory is `~/.claude/review-runs/<run id>`', '`wfwatch <run id> --once`',
                                 '~/.claude/scripts/quota.py read codex --new',
                                 '**A `review-code` result with `shortVotes` above 0 cannot be resumed into a complete one**'),
}


OLD_CAVEATS = ('cannot see a Codex run', 'has no resume cache', 'cannot bring one back', 'is not one of these swarms', 'It keeps no cache',
               'a run directory for Codex', '`workflow-resume` cannot see it', '`tools/agent-watch` cannot see it')


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def read_bytes(path):
    with open(path, 'rb') as handle:
        return handle.read()


def snapshot(top):
    return {path: read_bytes(path) for folder, _, names in os.walk(top) for path in (os.path.join(folder, name) for name in names)}


def write_all(root, files):
    for name, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
        with open(os.path.join(root, name), 'w', encoding='utf-8') as handle:
            handle.write(text)


def wait_for_a_new_second():
    time.sleep(1.02 - time.time() % 1)


def plant_repo(path, origin, uncommitted, same_second, nested, linked, submodule):
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 'p', 'GIT_AUTHOR_EMAIL': 'p@p',
           'GIT_COMMITTER_NAME': 'p', 'GIT_COMMITTER_EMAIL': 'p@p'}

    def git(*args):
        return subprocess.run(['git', '-C', path, *args], check=True, env=env, capture_output=True, text=True).stdout.strip()

    git('init', '-q', '-b', 'main')
    git('remote', 'add', 'origin', origin)
    if same_second:
        wait_for_a_new_second()
    write_all(path, BEFORE)
    git('add', *BEFORE)
    if submodule:
        os.mkdir(os.path.join(path, 'lib'))
        git('update-index', '--add', '--cacheinfo', f'160000,{OLD_COMMIT},lib')
    git('commit', '-qm', 'base')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    git('symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/main')
    base = git('rev-parse', 'HEAD')
    write_all(path, COMMITTED)
    git('add', *COMMITTED)
    if submodule:
        git('update-index', '--cacheinfo', f'160000,{NEW_COMMIT},lib')
    git('commit', '-qm', 'change')
    git('branch', 'feature')
    git('branch', 'unrelated', git('commit-tree', '-m', 'no parent', f'{base}^{{tree}}'))
    git('config', 'core.splitIndex', 'true')
    git('config', 'splitIndex.maxPercentChange', '0')
    git('update-index', '--split-index')
    if linked:
        git('worktree', 'add', '-q', '--detach', linked)
        path = linked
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
                 same_second=False, nested=False, base_ref=None, late=None, stop_at=None, in_home=False, home_in_repo=False,
                 codex_home=None, branch=None, submodule=False, run_dir=None, no_index=False, shims=False, resume=None,
                 resume_after=None, **stub):
        runner_env = os.path.join(os.path.dirname(runner), '..', '..', 'scripts', 'skill-env.sh')
        home, tools = os.path.join(base, 'home'), os.path.join(base, 'bin')
        main = self.repo = os.path.join(home if in_home else base, 'code', 'repo-\u00e9')
        self.log, self.scratch = os.path.join(base, 'log'), os.path.join(base, 'tmp')
        if home_in_repo:
            home = os.path.join(self.repo, 'home')
        self.dir = os.path.join(self.repo, 'run') if inside else os.path.join(base, run_dir or os.path.join(home, '.claude', 'review-runs', 'this'))
        for path in (self.repo, self.dir, self.log, self.scratch, home, tools):
            os.makedirs(path, exist_ok=True)
        linked = os.path.join(home, '.claude', 'review-worktrees', 'repo', 'one') if in_home else None
        self.against = plant_repo(main, origin, uncommitted, same_second, nested, linked, submodule)
        self.repo = linked or main
        if no_index:
            os.unlink(os.path.join(main, '.git', 'index'))
        os.makedirs(os.path.join(self.repo, repo_root), exist_ok=True)
        self.home, self.git_dir = home, os.path.join(main, '.git')
        git_before = snapshot(self.git_dir)
        write_all(home, {**HOSTILE_HOME, **{name: 'planted' for name in SECRET_PLACES + TOOL_PLACES}})
        os.symlink(self.repo, os.path.join(home, 'link-to-the-repository'))
        os.symlink(node, os.path.join(tools, 'node'))
        os.symlink(sys.executable, os.path.join(tools, 'python3'))
        os.symlink(shutil.which('cat'), os.path.join(tools, 'cat'))
        os.symlink(shutil.which('sleep'), os.path.join(tools, 'sleep'))
        if late:
            after, turn, command = late
            text = GIT_THAT_IS_OVERTAKEN.format(git=shutil.which('git'), after=after, turn='x' * turn,
                                                late=command.format(git=shutil.which('git'), repo=self.repo))
            executable(os.path.join(tools, 'git'), text)
        else:
            os.symlink(shutil.which('git'), os.path.join(tools, 'git'))
        executable(os.path.join(tools, 'claude'), STUB_CLAUDE)
        shims_dir = os.path.join(home, '.local', 'share', 'mise', 'shims')
        os.makedirs(shims_dir, exist_ok=True)
        if codex:
            executable(os.path.join(shims_dir if shims else tools, 'codex'), STUB_CODEX)
        if secrets:
            with open(os.path.join(home, '.secrets'), 'w', encoding='utf-8') as handle:
                handle.write(secrets)
        if settings:
            with open(os.path.join(home, '.claude', 'environment.json'), 'w', encoding='utf-8') as handle:
                json.dump(settings, handle)
        self.victim = os.path.join(base, 'victim')
        with open(self.victim, 'w', encoding='utf-8') as handle:
            handle.write('untouched')
        if link:
            stub['STUB_LINK'] = self.victim
        env = {'HOME': home, 'PATH': tools, 'STUB_LOG': self.log, 'TMPDIR': self.scratch, **stub}
        self.codex_home = codex_home and os.path.join(base, codex_home)
        if codex_home:
            os.makedirs(self.codex_home, exist_ok=True)
            env['CODEX_HOME'] = self.codex_home
        self.tiers = {tier: subprocess.run([sys.executable, runner_env, 'get', f'review_codex_{tier}'], capture_output=True,
                                           text=True, env=env, cwd=self.repo).stdout.split() for tier in TIERS}
        env.setdefault('STUB_MODELS', ','.join(value[0] for value in self.tiers.values() if value))
        write_all(self.dir, {'diff.txt': HAND_WRITTEN, 'files.txt': HAND_WRITTEN, 'result.json': '{"stale": true}'})
        args = ['check'] if form == 'check' else [
            self.dir, '--repo-root', os.path.join(self.repo, repo_root), '--default-branch', 'main', '--scale', '1',
            *(['--base', base_ref] if base_ref else []), *(['--branch', branch] if branch else [])]
        started = subprocess.Popen([node, runner] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   cwd=cwd or self.repo, env=env)
        if stop_at:
            self.stop_when_started(started, stop_at)
        stopped = time.time()
        try:
            self.output, _ = started.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            started.kill()
            self.output, _ = started.communicate()
        self.took = time.time() - stopped
        self.status = started.returncode
        self.journal = self.read_journal()
        self.again = None
        if resume is not None:
            self.first_calls = self.take_calls()
            if resume_after:
                subprocess.run(['/bin/sh', '-c', resume_after.format(git=shutil.which('git'), repo=self.repo)], check=True, capture_output=True)
            changed = {name: value for name, value in {**env, **resume}.items() if value is not None}
            self.again = subprocess.run([node, runner, 'resume', self.dir], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                        cwd=os.path.dirname(self.repo), env=changed, timeout=120)
        self.children = [int(name[4:]) for name in os.listdir(self.log) if name.startswith('pid-')]
        self.link_followed = read(self.victim) != 'untouched'
        git_after = snapshot(self.git_dir)
        self.git_changed = sorted(path for path in git_before.keys() | git_after.keys() if git_before.get(path) != git_after.get(path))
        self.scratch_left = os.listdir(self.scratch) + [name for name in os.listdir(home) if name.startswith('.run-codex-')]
        probe = os.path.join(self.log, 'sandbox.json')
        self.probe = json.loads(read(probe)) if os.path.exists(probe) else None
        self.key_on_disk = [path for path, data in snapshot(self.dir).items() if KEY.encode() in data]
        self.calls = self.take_calls()
        self.claude = os.path.exists(os.path.join(self.log, 'claude-was-called'))
        result = os.path.join(self.dir, 'result.json')
        self.result = json.loads(read(result)) if os.path.exists(result) else None
        progress = os.path.join(self.dir, 'progress.log')
        self.progress = read(progress) if os.path.exists(progress) else ''

    def read_journal(self):
        file = os.path.join(self.dir, 'journal.jsonl')
        return [json.loads(line) for line in read(file).splitlines()] if os.path.exists(file) else []

    def take_calls(self):
        files = [os.path.join(self.log, name) for name in sorted(os.listdir(self.log)) if name.startswith('codex-') and name.endswith('.json')]
        calls = [json.loads(read(file)) for file in files]
        for file in files:
            os.unlink(file)
        return calls

    def stop_when_started(self, started, stop_at):
        deadline = time.time() + 30
        while len([name for name in os.listdir(self.log) if name.startswith('pid-')]) < stop_at and time.time() < deadline:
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


def rules_of(profile):
    return [(json.loads(place), access) for place, access in RULE.findall(profile)]


def hidden_from(rules, path):
    over = [place for place in rules if (path + os.sep).startswith(place + os.sep)]
    return rules[max(over, key=len)] == 'deny' if over else ':root' not in rules


def profiles_in(args):
    return [value for value in args if value.startswith('permissions.demeter_review={filesystem={')]


def check_probe(run, say):
    if not run.probe:
        say('the sandbox was not tried before the review')
        return
    shown, hidden = run.probe['args'][-2:]
    rules = dict(rules_of(' '.join(profiles_in(run.probe['args']))))
    if run.probe['exist'] != [True, True] or not hidden.startswith(run.home + os.sep) or not hidden_from(rules, hidden) or hidden_from(rules, shown):
        say(f'the probe does not try a file that the profile hides in the home folder: {shown}, {hidden}')
    if hidden in rules or os.path.dirname(hidden) in rules and ':root' not in rules:
        say(f'the probe hides {hidden} with a rule of its own, which no reviewer gets')


def check_reads(run, say):
    for call in run.calls:
        profile = profiles_in(call['args'])
        if len(profile) != 1 or not profile[0].endswith('},network={enabled=false}}') or 'default_permissions="demeter_review"' not in call['args']:
            say(f'a codex exec call does not run under one profile with no network: {profile}')
            return
        listed = rules_of(profile[0])
        rules = call['rules'] = dict(listed)
        if len(listed) != len(rules):
            say('a path has two rules, which Codex refuses to parse')
        if [place for place in rules if rules[place] not in ('read', 'deny')] != [call['work']] or rules[call['work']] != 'write':
            say(f'a reviewer can write more than its own directory: {listed}')
        later = LATER_SECRETS if sys.platform == 'darwin' else ()
        secrets = [os.path.join(run.home, name) for name in SECRET_PLACES + ('.gitconfig',) + later] + [run.codex_home or run.home + '/.codex', run.dir]
        for place in secrets:
            if not hidden_from(rules, place):
                say(f'a reviewer can read {place}')
        for place in [run.repo, run.git_dir, call['work'], '/usr'] + [os.path.join(run.home, name) for name in TOOL_PLACES]:
            if hidden_from(rules, place):
                say(f'a reviewer cannot read {place}, which it needs')
        for used in OLDER_SANDBOX:
            if any(value == used or value.startswith(used + '=') for value in call['args']):
                say(f'{used} is set, and Codex then ignores the profile')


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
        if '`mktemp -d "${TMPDIR:-/tmp}/review.XXXXXX"`' not in call['prompt']:
            say('a codex exec prompt does not give mktemp a path under TMPDIR')
        if HAND_WRITTEN in call['prompt'] or call['prompt'].count('+planted copy') != 1:
            say('a codex exec prompt carries a hand-written payload, or an identical copy twice')
        if not call['work_exists'] or (call['work'] + os.sep).startswith(run.repo + os.sep):
            say(f'a codex exec call works in {call["work"]}, which is missing or inside the reviewed repository')
        work = call['args'][call['args'].index('-C') + 1]
        temp = f'TMPDIR={json.dumps(work)},TMPPREFIX={json.dumps(os.path.join(work, "zsh"))}'
        config = [value for flag, value in zip(call['args'], call['args'][1:]) if flag == '-c']
        for pinned in ('model_provider="openai"', 'approval_policy="never"', 'allow_login_shell=false',
                       'include_permissions_instructions=false', 'include_environment_context=false',
                       f'shell_environment_policy={{inherit="core",set={{{temp},GIT_CONFIG_GLOBAL="/dev/null"}}}}'):
            if pinned not in config:
                say(f'a codex exec call does not set {pinned}: {config}')
        for loose in loose_objects(call['schema']):
            say(f'a schema handed to codex is not strict: {loose}')
    check_reads(run, say)
    check_probe(run, say)


def with_limits(base, runner, limits, shell):
    source = read(runner)
    if shell:
        source = source.replace("'/bin/sh'", f"'{shell}'")
    for name, value in limits.items():
        source, found = re.subn(rf'^const {name} = .*$', f'const {name} = {value}', source, flags=re.M)
        if found != 1:
            raise SystemExit(f'{runner} no longer sets {name} in one line')
    skill = os.path.dirname(runner)
    copy = os.path.join(base, 'claude', 'skills', 'review-code')
    shutil.copytree(skill, copy)
    shutil.copytree(os.path.join(skill, '..', '..', 'scripts'), os.path.join(base, 'claude', 'scripts'))
    executable(os.path.join(copy, 'run-codex.js'), source)
    return os.path.join(copy, 'run-codex.js')


def drive(problems, profile, node, runner):
    lenses = dict(LENS_TIER.findall(read(os.path.join(os.path.dirname(runner), 'workflow.js'))))

    def case(name, limits=None, shell=None, **options):
        with tempfile.TemporaryDirectory() as base:
            base = os.path.realpath(base)
            used = with_limits(base, runner, limits, shell) if limits else runner
            run = Run(base, node, used, **options)
        say = lambda text: problems.append(f'{profile}: {name}: {text}')
        if run.claude:
            say('claude was called; it must never stand in for codex')
        return run, say

    def expect_status(run, say, status):
        if run.status != status:
            say(f'exit {run.status}, expected {status}: {run.output.strip()[:300]}')
        if status == 0 and run.scratch_left:
            say(f'the scratch folders of the reviewers are left behind: {run.scratch_left}')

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
    if run.git_changed:
        say(f'the reviewed repository was written: {run.git_changed}')
    if [(f['file'], f['line']) for f in result.get('confirmed') or []] != [('a.py', 1), ('b.py', 1)]:
        say(f'the planted findings did not reach result.json: {result.get("confirmed")!r}')
    if any(call['key'] for call in run.calls):
        say('CODEX_API_KEY reached codex although a saved login exists')

    run, say = case('key from ~/.secrets', codex_home='home/.codex', secrets=f'export CODEX_API_KEY="{KEY}"\n')
    expect_status(run, say, 0)
    check_calls(run, say)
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
        'a sandbox that hides nothing': ('does not hide a file', {'STUB_LOGIN': '1', 'STUB_OPEN_SANDBOX': '1'}),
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
    if KEY in run.output + run.progress or run.key_on_disk:
        say(f'a failure line from codex carried the key into the output, progress.log or {run.key_on_disk}')

    run, say = case('a linked worktree inside the home folder', in_home=True, codex_home='login', STUB_LOGIN='1')
    expect_status(run, say, 0)
    check_calls(run, say)
    for call in run.calls:
        if not hidden_from(call.get('rules', {}), os.path.join(run.home, 'code', 'repo-\u00e9', 'a.py')):
            say('a reviewer of a worktree can read the main checkout')
            break
    if run.git_changed:
        say(f'the reviewed repository was written: {run.git_changed}')

    run, say = case('the home folder inside the repository', home_in_repo=True, STUB_LOGIN='1')
    expect_status(run, say, 2)
    if run.calls or 'holds your home directory' not in run.output:
        say(f'credentials that cannot be hidden did not stop the review: {run.output.strip()[:300]}')

    run, say = case('--base names a branch', base_ref='feature', STUB_LOGIN='1')
    expect_status(run, say, 0)
    if [(run.result or {}).get(key) for key in ('base', 'mergeBase')] != ['feature', run.against['head']] or 'base feature' not in run.output:
        say(f'the review is not against the base asked for: {run.output.strip()[:300]}')
    if not run.calls or any('+y = 2' not in call['prompt'] or COMMITTED['a.py'] in call['prompt'] for call in run.calls):
        say('the diff is not the change since the base asked for')

    run, say = case('--base repeats the base a result.json recorded', base_ref='refs/remotes/origin/main', STUB_LOGIN='1')
    expect_status(run, say, 0)
    check_calls(run, say)
    if {key: (run.result or {}).get(key) for key in run.against} != run.against:
        say(f'the base /unpause passes back gives another range: {run.output.strip()[:300]}')

    run, say = case('a base with no common commit', base_ref='unrelated', STUB_LOGIN='1')
    expect_status(run, say, 0)
    check_calls(run, say)

    run, say = case('a base that does not exist', base_ref='no-such-branch', STUB_LOGIN='1')
    expect_status(run, say, 2)
    if run.calls:
        say('a reviewer was started')

    whole, listed = '--unified=3', '--name-status'
    for name, late, uncommitted in (
            ('a commit', (whole, 1, LATE_COMMIT), UNCOMMITTED), ('a new file', (whole, 1, LATE_FILE), UNCOMMITTED),
            ('a second edit of a changed file', (whole, 1, LATE_EDIT), UNCOMMITTED),
            ('a new file, at the last read,', (whole, 2, LATE_FILE), UNCOMMITTED),
            ('a new change in a file that was put back', (listed, 1, LATE_CHANGE), {**UNCOMMITTED, 'a.py': BEFORE['a.py']})):
        run, say = case(f'{name} lands while the diff is read', late=late, uncommitted=uncommitted, STUB_LOGIN='1')
        expect_status(run, say, 2)
        if run.calls or 'changed while its diff was read' not in run.output:
            say(f'the review ran on a diff that is not of the recorded state: {run.output.strip()[:300]}')

    for name, leftovers in (('an edit', {'b.py': 'left over\n'}), ('an untracked file', {'not added.txt': 'left over\n'})):
        run, say = case(f'an incoming branch, in a worktree with {name} left over', branch='theirs', uncommitted=leftovers, STUB_LOGIN='1')
        expect_status(run, say, 2)
        if run.calls or not set(leftovers) <= set(re.findall(r'(?:M|\?\?) "?([^"\n]+)', run.output)):
            say(f'reviewers can open a file that the author never pushed, or it is not named: {run.output.strip()[:300]}')

    run, say = case('an incoming branch, against a named base', branch=HOSTILE_BRANCH, base_ref='unrelated', uncommitted={}, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if (run.result or {}).get('base') != 'unrelated':
        say(f'the base asked for is dropped: {run.output.strip()[:300]}')
    if not run.calls or any(COMMITTED['a.py'] not in call['prompt'] or f'incoming changes on branch {HOSTILE_BRANCH}' not in call['prompt']
                            for call in run.calls):
        say('a prompt lacks what the author pushed, or the name of the branch')

    for base_ref, base, merge_base in (('main~0', 'refs/remotes/origin/main~0', 'mergeBase'), ('HEAD~0', 'HEAD~0', 'head')):
        run, say = case(f'--base {base_ref}', base_ref=base_ref, STUB_LOGIN='1')
        expect_status(run, say, 0)
        if [(run.result or {}).get(key) for key in ('base', 'mergeBase')] != [base, run.against[merge_base]]:
            say(f'the base does not resolve as Step 1 of the skill resolves it: {run.output.strip()[:300]}')

    run, say = case('a checkout with no index', no_index=True, STUB_LOGIN='1')
    expect_status(run, say, 0)
    check_calls(run, say)

    run, say = case('a submodule moves', submodule=True, STUB_LOGIN='1')
    expect_status(run, say, 0)
    if not run.calls or any(f'-Subproject commit {OLD_COMMIT}\n+Subproject commit {NEW_COMMIT}\n' not in call['prompt'] for call in run.calls):
        say('the settings of the user hid the new commit of a submodule')

    run, say = case('a run directory outside the home folder', run_dir='run', STUB_LOGIN='1')
    expect_status(run, say, 2)
    if run.calls or 'mktemp -d ~/.claude/review-runs/wf_codex-XXXXXX' not in run.output:
        say(f'the diff was saved where the reviewers of another repository can read it: {run.output.strip()[:300]}')

    run, say = case('every skeptic leaves out its claims once', STUB_LOGIN='1', STUB_SHORT='once')
    expect_status(run, say, 0)
    skeptics = len([call for call in run.calls if not call['lens']])
    if skeptics != 12 or (run.result or {}).get('complete') is not True:
        say(f'{skeptics} skeptic calls for 2 panels of 3, expected each asked twice: {run.output.strip()[:300]}')
    run, say = case('every skeptic always leaves out its claims', STUB_LOGIN='1', STUB_SHORT='always', resume={})
    expect_status(run, say, 4)
    skeptics = len([call for call in run.first_calls if not call['lens']])
    if 'Start this review again in a new run dir' not in run.output or 'run-codex.js resume' in run.output:
        say(f'a short ballot is told to resume, which would keep it: {run.output.strip()[-300:]}')
    if run.again.returncode != 4 or run.calls:
        say(f'the reason to start again no longer holds: resume exits {run.again.returncode} after {len(run.calls)} calls')
    if skeptics != 18 or (run.result or {}).get('confirmed') != []:
        say(f'{skeptics} skeptic calls for 2 panels of 3, expected each asked three times: {run.output.strip()[:300]}')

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

    def expect_continued(run, say, lenses_again, skeptics_again):
        if run.again.returncode != 0 or (run.result or {}).get('complete') is not True:
            say(f'resume exits {run.again.returncode}, or the review is not complete: {run.again.stdout.strip()[:300]}')
        again = [call['lens'] for call in run.calls]
        if sorted(filter(None, again)) != sorted(lenses_again) or again.count(None) != skeptics_again:
            say(f'resume ran {again}, expected {lenses_again} and {skeptics_again} skeptics')
        if [(f['file'], f['line']) for f in (run.result or {}).get('confirmed') or []] != [('a.py', 1), ('b.py', 1)]:
            say(f'the findings are not those of a whole review: {(run.result or {}).get("confirmed")!r}')
        ran, kept = len(run.calls), len(run.first_calls) + len(run.calls)
        if f'{ran} reviewers ran and ' not in run.again.stdout or kept < ran:
            say(f'resume does not say what it cost: {run.again.stdout.strip()[:300]}')

    for source in ('stderr', 'event'):
        run, say = case(f'a usage limit stops the skeptics, told on {source}', STUB_LOGIN='1', STUB_LIMIT=source, resume={'STUB_LIMIT': None})
        expect_status(run, say, 5)
        for part in ("You've hit your usage limit. Try again at 3:15 PM.", f"run-codex.js resume '{run.dir}'"):
            if part not in run.output:
                say(f'the message lacks {part!r}: {run.output.strip()[:300]}')
        if run.journal[-1:] != [{'type': 'ended', 'code': 5}]:
            say(f'the journal does not end with the exit: {run.journal[-1:]}')
        expect_continued(run, say, [], 6)

    run, say = case('one reviewer dies, then the review is resumed', STUB_LOGIN='1', STUB_DEAD='security', resume={'STUB_DEAD': None})
    expect_status(run, say, 4)
    expect_continued(run, say, ['security'], 0)

    run, say = case('a commit lands before the resume', STUB_LOGIN='1', resume={}, resume_after=LATE_COMMIT)
    expect_status(run, say, 0)
    every_lens = [call['lens'] for call in run.first_calls if call['lens']]
    expect_continued(run, say, every_lens, 6)

    run, say = case('a finished review is resumed', secrets=f'export CODEX_API_KEY="{KEY}"\n', resume={})
    expect_status(run, say, 0)
    expect_continued(run, say, [], 0)
    keys = [entry['key'] for entry in run.journal if entry['type'] == 'started']
    results = [entry['key'] for entry in run.journal if entry['type'] == 'result']
    if len(set(keys)) != len(run.first_calls) or sorted(keys) != sorted(results) or run.journal[-1] != {'type': 'ended', 'code': 0}:
        say(f'the journal does not hold one start and one result for each reviewer: {len(keys)}, {len(results)}, {len(run.first_calls)}')
    if run.key_on_disk:
        say(f'the key is in {run.key_on_disk}')

    run, say = case('codex only in the mise shims folder', shims=True, STUB_LOGIN='1')
    expect_status(run, say, 0)

    run, say = case('stopped', stop_at=12, STUB_LOGIN='1', STUB_HANG='1', resume={'STUB_HANG': None})
    expect_status(run, say, 1)
    check_survivors(run, say, 12)
    if run.journal[-1:] != [{'type': 'ended', 'code': 1}]:
        say(f'a stopped review does not end its journal: {run.journal[-1:]}')
    expect_continued(run, say, every_lens, 6)

    run, say = case('timed out', limits={'AGENT_TIMEOUT_MS': 2000}, STUB_LOGIN='1', STUB_HANG='1')
    expect_status(run, say, 1)
    check_survivors(run, say, 2)

    deaf = {'KILL_AFTER_SECONDS': 1}
    run, say = case('stopped, and codex ignores SIGTERM', limits=deaf, stop_at=12, STUB_LOGIN='1', STUB_HANG='1', STUB_DEAF='1')
    expect_status(run, say, 1)
    check_survivors(run, say, 12)

    run, say = case('timed out, and codex ignores SIGTERM', limits={**deaf, 'AGENT_TIMEOUT_MS': 2000}, STUB_LOGIN='1', STUB_HANG='1', STUB_DEAF='1')
    expect_status(run, say, 1)
    check_survivors(run, say, 2)
    if run.took > 30:
        say(f'the run waited {run.took:.0f}s for agents that ignore SIGTERM')

    dash = shutil.which('dash')
    if dash:
        run, say = case('timed out, and /bin/sh is dash', limits={**deaf, 'AGENT_TIMEOUT_MS': 2000}, shell=dash, STUB_LOGIN='1', STUB_HANG='1', STUB_DEAF='1')
        expect_status(run, say, 1)
        check_survivors(run, say, 2)
        if run.took > 30:
            say(f'dash refused the kill, and the run waited {run.took:.0f}s')

    run, say = case('the model list hangs', limits={'PROBE_TIMEOUT_MS': 6000}, STUB_LOGIN='1', STUB_SLOW_LIST='1')
    expect_status(run, say, 0)
    check_survivors(run, say, 2)
    if run.took > 30:
        say(f'the run waited {run.took:.0f}s for the model list')

    run, say = case('stopped while the model list hangs', stop_at=2, STUB_LOGIN='1', STUB_SLOW_LIST='1')
    expect_status(run, say, 1)
    check_survivors(run, say, 2)
    if run.took > 30:
        say(f'the stop took {run.took:.0f}s')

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
    linked = [name for name in names() if os.path.islink(os.path.join(REPO, 'profiles', name, os.path.dirname(SKILL_ENV)))]
    if not linked:
        problems.append('no profile reaches its scripts through a link, so the default of the Pi was not checked')
    for profile in linked:
        answer = provider_default(read(os.path.join(REPO, 'profiles', profile, SKILL_ENV)), marker=True)
        if answer != 'claude':
            problems.append(f'{profile}: review_provider defaults to {answer!r} on a machine with {PI_MARKER}, which has no codex on its PATH')


def print_under(command, cwd, home):
    return subprocess.run(['/bin/sh', '-c', command], cwd=cwd, capture_output=True, text=True,
                          env={'PATH': os.environ['PATH'], 'HOME': home, 'GIT_CONFIG_NOSYSTEM': '1'})


def check_commands(problems, profile, skill):
    steps, scale, rest = read(skill).partition('\n## Step 2: ')
    _, pin, pinned = rest.partition('\n## Step 4b: ')
    if not scale or not pin:
        problems.append(f'{profile}: review-code/SKILL.md has no Step 2 or no Step 4b')
        return
    text = steps + pinned.partition('\n## ')[0]
    commands = [line for line in text.splitlines() if line.startswith('git ')] + re.findall(r'`(git --no-pager diff [^`]+)`', text)
    ran = set()
    with tempfile.TemporaryDirectory() as base:
        base = os.path.realpath(base)
        repo, clean, hostile = (os.path.join(base, name) for name in ('repo-\u00e9', 'clean', 'hostile'))
        for path in (repo, clean, hostile):
            os.mkdir(path)
        write_all(hostile, HOSTILE_HOME)
        write_all(clean, {'.gitconfig': '[user]\n\tname = p\n\temail = p@p\n'})
        planted = plant_repo(repo, 'https://elsewhere.planted/a/b.git', {'b.py': UNCOMMITTED['b.py']}, False, False, None, True)
        print_under('git commit -qam later', repo, clean)
        write_all(repo, {'copy-1.txt': 'edited\n', 'not added.txt': UNCOMMITTED['not added.txt']})
        values = {'<merge base>': planted['mergeBase'], '<base sha>': planted['mergeBase'], '<base>': 'main', '<DEFAULT_BRANCH>': 'main',
                  '<NAME>': 'main', '<REVIEW_WT>': repo, '<file>': 'b.py', '<path>': 'not added.txt'}
        for written in commands:
            words = re.sub(r"^git (-C '<REVIEW_WT>' )?(--no-pager )?", '', written).split()
            if words[0] in ('fetch', 'checkout') or words[:2] == ['worktree', 'add']:
                continue
            command = re.sub(r'<[^<>]+>', lambda found: values.get(found.group(), found.group()), written)
            wanted, got = print_under(command, repo, clean), print_under(command, repo, hostile)
            if not wanted.stdout or wanted.stderr:
                problems.append(f'{profile}: review-code prints a command that does not run: {written}: {wanted.stderr.strip()}')
            if (got.returncode, got.stdout) != (wanted.returncode, wanted.stdout):
                problems.append(f'{profile}: a git setting changes what this prints: {written}: {(got.stdout or got.stderr)[:200]!r}')
            if "'^@@'" in written and wanted.stdout != '@@ -2 +2 @@ top\n':
                problems.append(f'{profile}: the changed lines come with context: {written}: {wanted.stdout!r}')
            ran.add(' '.join(word for word in words[:2] if not word.startswith("'")) if words[0] == 'diff' else words[0])
    owed = {'diff --stat', 'diff --name-status', 'diff --unified=3', 'diff --unified=0', 'diff --no-index', 'ls-files', 'status', 'log', 'for-each-ref'}
    if owed - ran:
        problems.append(f'{profile}: review-code/SKILL.md no longer prints {sorted(owed - ran)}')


def load(path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('loaded', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_waiting_label(problems, profile):
    claude = os.path.join(REPO, 'profiles', profile, '.claude')
    ids = {'<wf_codex id>': 'wf_codex-Ab12Cd', '<wf id>': 'wf_ab12cd34-567'}
    labels = [re.sub('|'.join(ids), lambda found: ids[found.group()], label)
              for label in re.findall(r'review=in-flight:([^`\']+)', read(os.path.join(claude, 'skills', 'autopilot', 'SKILL.md')))]
    for wanted in ([ids['<wf id>']], list(ids.values())):
        for reader in ('scripts/run-checklist.py', 'hooks/notify.py'):
            handle = load(os.path.join(claude, reader)).WORKFLOW_HANDLE
            if not any(handle.findall(label) == wanted for label in labels):
                problems.append(f'{profile}: autopilot gives no label in which {reader} reads {" and ".join(wanted)}')


def check_one_rule_for_both(problems, profile):
    for folder, _, names in os.walk(os.path.join(REPO, 'profiles', profile, SKILLS)):
        for name in names:
            if name.endswith('.md'):
                text = re.sub(r'\s+', ' ', read(os.path.join(folder, name)))
                for caveat in OLD_CAVEATS:
                    if caveat in text:
                        problems.append(f'{profile}: {os.path.relpath(os.path.join(folder, name), REPO)} says again: {caveat!r}')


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

    found = discover('skills', 'scripts', 'hooks')
    if not found:
        print(f'0 problem(s): {vacuous("skills", "scripts", "hooks")}')
        return 1

    problems = []
    if '"npm:@openai/codex"' not in read(os.path.join(REPO, 'mise', 'global.toml')):
        problems.append('mise/global.toml does not install npm:@openai/codex')
    check_defaults(problems, found)
    node = node_path()
    for profile in found:
        check_prose(problems, profile)
        check_commands(problems, profile, os.path.join(REPO, 'profiles', profile, SKILLS, 'review-code', 'SKILL.md'))
        check_waiting_label(problems, profile)
        check_one_rule_for_both(problems, profile)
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
        print(f'node is absent, so run-codex.js was NOT driven; the pins passed for {", ".join(found)}')
        return 1
    print(f'ok: run-codex.js driven and the provider pins hold in {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
