#!/usr/bin/env python3
"""Drive wtclean in planted repos: the dry run predicts exactly what the apply destroys."""

import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rc_discovery import HELPER_SPAN, MARKER, rc_copies, span

STALE_DAYS = 90
OLD_DAYS = 200

RUNNER = """set -u
: "${WT_ROOT:=.claude/worktrees}"
: "${WT_STALE_DAYS:=90}"
. "$SPAN"
wtclean "$@"
"""

SUMMARY = (
    ('dry', ('to remove', 'to delete')),
    ('apply', ('removed', 'deleted')),
)

RULES = """check-wtclean-counts.py - wtclean's preview predicts what its apply destroys.

what it checks:

  every file directly under a profiles/<profile>/ directory that defines
  `alias freshen=`, discovered rather than listed - the same copies
  check-worktree-rcs.py pins byte-identical. rc_discovery.py owns that
  discovery and the anchors, so the helper span is asked for by name here
  rather than bounded again. each one is extracted, sourced under bash, and
  driven against planted git repositories. for each copy and each planted
  state:

    the dry run mutates nothing          the worktree directory and the local
                                         branch both still exist after a bare
                                         `wtclean`. a preview that has to
                                         delete a branch to find out whether it
                                         would is not a preview
    both runs report the same counts     the `N worktree(s) to remove, N
                                         branch(es) to delete` line and the `N
                                         worktree(s) removed, N branch(es)
                                         deleted` line carry the same two
                                         numbers on the same state
    a deleted branch is counted          whether the branch survived is read
                                         from git rather than from the output,
                                         and compared against the count. a
                                         branch gone from refs/heads beside a
                                         zero branch count is the defect this
                                         file is named for, and a branch still
                                         present beside a non-zero one is its
                                         mirror

  the planted states, each a bare remote, a clone, and one worktree on a
  feature branch:

    gone        the branch was pushed and then deleted on the remote. one
                unmerged commit. the observed case
    absorbed    the branch was pushed, squash-merged into the default branch,
                and backdated past the staleness cutoff. the default branch
                already holds its changes by a commit that is not its own
    unmerged    the branch was pushed, never merged, and backdated past the
                cutoff. the default branch does not hold its changes
    keep        the `gone` state, swept with --keep-branches. no branch is
                touched and the count stays zero on both paths

  it reports how many copies it drove and how many states each one was driven
  through.

  FEWER THAN TWO RC COPIES is the error that means every assertion above would
  pass vacuously, and a span that cannot be located is a separate failure
  reported as the anchor failure it is. those used to be one thing, and that
  was the defect: a copy counted only once its span extracted, so a changed
  anchor emptied the list and this file answered `every assertion would pass
  vacuously` - a sentence about coverage - while check-worktree-rcs.py called
  the same cause an anchor failure. one cause, two diagnoses. the vacuous
  guard now answers `are there rc copies` and the anchor answers for itself,
  in rc_discovery.py's one wording.

what it is written against:

  wtclean's worktree loop removed a worktree, incremented `removed`, deleted
  the branch, echoed `branch <name> deleted` - and never touched `branches`.
  `branches` was incremented only in the second loop, the one sweeping branches
  no worktree holds, so a branch deleted alongside its worktree was reported in
  prose and counted nowhere. observed on a real run:

      removed  <branch> - branch deleted on remote
               branch <branch> deleted

    1 worktree(s) removed, 0 branch(es) deleted, 0 skipped.

  the dangerous half was the preview, not the summary. the dry-run fork echoed
  `would remove`, incremented `removed` and continued, so it never reached the
  branch block at all: a bare `wtclean` previewed `0 branch(es) to delete` and
  `wtclean -y` on the same state then deleted that branch. a preview that
  under-reports what the apply destroys is wrong in the one direction a preview
  may not be wrong in.

  the summary is also the signal autopilot Step 10d is told in bold to trust
  rather than freshen's exit status, because the pull half prints two error
  lines above a sweep that succeeded. so on every run that reclaimed a
  worktree-attached branch, the number a skill was instructed to read was
  wrong.

why the predicate had to change with the counter

  the two paths cannot report the same number while the apply decides by
  running `git branch -d`, because that command's outcome is not knowable
  without running it - and running it is what a dry run may not do. so the
  fate is settled once, before the fork, and both paths act on it.

  `_wt_absorbed` is the test the second loop already used, and shell/AGENTS.md
  already recorded why: `git branch -d` compares against the upstream when one
  is set, so a branch equal to its own upstream passes whatever the default
  branch contains. measured in the planted states above: the old code deleted
  the `unmerged` branch, which is pushed, stale and absent from the default
  branch - while wtclean's own header comment says `unmerged stale ones are
  kept and reported`. the old predicate contradicted the function's documented
  contract, and sharing the sweep's predicate is what makes the code do what it
  says.

why this is driven and not a text assertion

  the property is an equality between two executions of the same function on
  the same state. no pattern over the source establishes it.

  check-worktree-rcs.py pins these four copies byte-identical, which
  structurally cannot see a regression applied identically to all of them, and
  check-transform.py cannot see them at all - it walks only
  profiles/<profile>/.claude, and these are dotfiles beside that directory.
  that checker's own rules decline a driven harness for the freshen gate, on
  the grounds that standing up a throwaway repository on every suite run costs
  more than it buys when an inverted gate is loud on its first invocation. the
  reasoning inverts here: an undercounting summary is silent forever, and this
  one drifted unnoticed until somebody read two adjacent lines of one run's
  output and saw them contradict each other.

  measured before it was built: the span parses standalone under both `bash -n`
  and `zsh -n`, and the only names it reads from outside itself are WT_ROOT and
  WT_STALE_DAYS, which the runner supplies.

what it does not catch

  the wording of any line. the assertions are over the two summary numbers and
  over what git holds afterwards, never over the prose - so a message may be
  reworded freely, which is deliberate, since pinning a line verbatim is how a
  defence ends up forbidding the feature instead of the attack. a first draft
  did carry one text assertion, that a `branch ... deleted` line never sits
  beside a zero count, and it was dropped for two reasons worth keeping: it
  matched the worktree line, whose own reason text reads `branch deleted on
  remote`, and the state-based assertion beside it already proves the same
  thing from git without pinning a word.

  the summary line's two numbers are found by their phase words - `to remove`
  and `to delete` for the preview, `removed` and `deleted` for the apply -
  because the preview and the apply must be told apart. a run whose summary
  line is absent entirely is a failure rather than a skip.

  it also drives bash only. the span is portable by a rule
  check-worktree-rcs.py enforces separately, and one of the four copies is a
  .bashrc, so bash is the shell every copy must work under.
"""


def git(cwd, *args, allow_failure=False, env=None):
    environment = dict(os.environ)
    environment.update(env or {})
    environment.setdefault('GIT_AUTHOR_NAME', 'wtclean test')
    environment.setdefault('GIT_AUTHOR_EMAIL', 'wtclean@test')
    environment.setdefault('GIT_COMMITTER_NAME', 'wtclean test')
    environment.setdefault('GIT_COMMITTER_EMAIL', 'wtclean@test')
    environment['GIT_CONFIG_GLOBAL'] = os.path.join(cwd, '.absent-gitconfig')
    environment['GIT_CONFIG_SYSTEM'] = os.path.join(cwd, '.absent-gitconfig')
    done = subprocess.run(('git',) + args, cwd=cwd, env=environment,
                          capture_output=True, text=True)
    if done.returncode and not allow_failure:
        raise RuntimeError(
            f'git {" ".join(args)} in {cwd} exited {done.returncode}:\n'
            f'{done.stdout}{done.stderr}')
    return done.stdout.strip()


def commit(cwd, name, days_ago=0):
    with open(os.path.join(cwd, name), 'w', encoding='utf-8') as handle:
        handle.write(f'{name}\n')
    git(cwd, 'add', name)
    env = {}
    if days_ago:
        stamp = f'@{int(time.time()) - days_ago * 86400} +0000'
        env = {'GIT_AUTHOR_DATE': stamp, 'GIT_COMMITTER_DATE': stamp}
    git(cwd, 'commit', '-q', '-m', f'add {name}', env=env)


def plant(state):
    """A bare remote, a clone on `main`, and one worktree on a feature branch."""
    tmp = tempfile.mkdtemp(prefix='wtclean-')
    remote = os.path.join(tmp, 'remote.git')
    checkout = os.path.join(tmp, 'main')
    worktree = os.path.join(tmp, 'worktree')
    branch = f'feature-{state}'

    git(tmp, 'init', '-q', '--bare', '-b', 'main', remote)
    git(tmp, 'clone', '-q', remote, checkout)
    commit(checkout, 'base.txt')
    git(checkout, 'push', '-q', '-u', 'origin', 'main')
    git(checkout, 'remote', 'set-head', 'origin', '-a')

    git(checkout, 'branch', branch)
    git(checkout, 'worktree', 'add', '-q', worktree, branch)
    commit(worktree, f'{state}.txt', days_ago=0 if state == 'gone' else OLD_DAYS)
    git(checkout, 'push', '-q', '-u', 'origin', branch)

    if state in ('gone', 'keep'):
        git(checkout, 'push', '-q', 'origin', '--delete', branch)
    elif state == 'absorbed':
        git(checkout, 'merge', '-q', '--squash', branch)
        git(checkout, 'commit', '-q', '-m', f'squash in {branch}')
        git(checkout, 'push', '-q', 'origin', 'main')

    return tmp, checkout, worktree, branch


def sweep(script, checkout, *args):
    environment = dict(os.environ)
    environment['SPAN'] = script
    environment['WT_STALE_DAYS'] = str(STALE_DAYS)
    environment['GIT_CONFIG_GLOBAL'] = os.path.join(checkout, '.absent-gitconfig')
    environment['GIT_CONFIG_SYSTEM'] = os.path.join(checkout, '.absent-gitconfig')
    done = subprocess.run(('bash', '-c', RUNNER, 'wtclean') + args,
                          cwd=checkout, env=environment,
                          capture_output=True, text=True)
    return done.stdout, done.stderr, done.returncode


def counts(output, phase):
    """The two numbers on the summary line, or None when it is absent."""
    worktree_word, branch_word = dict(SUMMARY)[phase]
    for line in output.splitlines():
        if 'worktree(s)' not in line or 'branch(es)' not in line:
            continue
        if worktree_word not in line or branch_word not in line:
            continue
        pieces = line.replace(',', ' ').split()
        numbers = [piece for piece in pieces if piece.isdigit()]
        if len(numbers) >= 2:
            return int(numbers[0]), int(numbers[1]), line.strip()
    return None


# state -> (extra arguments, whether the apply deletes the branch)
STATES = (
    ('gone', (), True),
    ('absorbed', (), True),
    ('unmerged', (), False),
    ('keep', ('--keep-branches',), False),
)


def drive(where, script, problems):
    driven = 0
    for state, extra, deletes in STATES:
        tmp = None
        try:
            tmp, checkout, worktree, branch = plant(state)
        except (RuntimeError, OSError) as failure:
            problems.append(
                f'{where}: could not plant the {state!r} state, so its '
                f'assertions would pass vacuously: {failure}')
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)
            continue
        try:
            arguments = ('--no-fetch',) + extra
            out, err, code = sweep(script, checkout, *arguments)
            preview = counts(out, 'dry')
            if preview is None:
                problems.append(
                    f'{where}: the {state!r} dry run printed no summary line '
                    f'(exit {code}). stdout:\n{out}\nstderr:\n{err}')
                continue

            if not os.path.isdir(worktree):
                problems.append(
                    f'{where}: the {state!r} dry run removed the worktree. a '
                    f'bare wtclean must mutate nothing - that is the whole of '
                    f'what makes it a preview')
            if not git(checkout, 'branch', '--list', branch, allow_failure=True):
                problems.append(
                    f'{where}: the {state!r} dry run deleted branch {branch!r}. '
                    f'a preview may not delete a branch to work out whether it '
                    f'would delete it')

            out, err, code = sweep(script, checkout, *arguments, '-y')
            applied = counts(out, 'apply')
            if applied is None:
                problems.append(
                    f'{where}: the {state!r} apply printed no summary line '
                    f'(exit {code}). stdout:\n{out}\nstderr:\n{err}')
                continue

            if preview[:2] != applied[:2]:
                problems.append(
                    f'{where}: the {state!r} preview and the apply disagree on '
                    f'the same state - the preview said {preview[0]} '
                    f'worktree(s) and {preview[1]} branch(es), the apply '
                    f'reported {applied[0]} and {applied[1]}. the preview has '
                    f'to predict the two numbers the apply reports, or it is '
                    f'not a preview:\n    dry   {preview[2]}\n    apply '
                    f'{applied[2]}')

            gone = not git(checkout, 'branch', '--list', branch,
                           allow_failure=True)
            if gone != deletes:
                problems.append(
                    f'{where}: the {state!r} apply '
                    f'{"deleted" if gone else "kept"} branch {branch!r}, want '
                    f'it {"deleted" if deletes else "kept"}')
            if gone and applied[1] == 0:
                problems.append(
                    f'{where}: the {state!r} apply deleted branch {branch!r} '
                    f'and reported 0 branch(es) deleted. that contradiction is '
                    f'the defect this checker is named for:\n    '
                    f'{applied[2]}')
            if not gone and applied[1] != 0:
                problems.append(
                    f'{where}: the {state!r} apply kept branch {branch!r} and '
                    f'reported {applied[1]} branch(es) deleted:\n    '
                    f'{applied[2]}')
            driven += 1
        except RuntimeError as failure:
            problems.append(f'{where}: driving the {state!r} state failed: '
                            f'{failure}')
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return driven


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == 'rules':
            print(RULES, end='')
            return 0
        print(f'usage: tests/{os.path.basename(__file__)} [rules]')
        return 2

    if not shutil.which('git') or not shutil.which('bash'):
        print('git and bash are both needed to drive wtclean')
        return 1

    problems = []
    copies, searched = rc_copies(problems)

    if len(copies) < 2:
        print(f'{len(copies)} copy(ies) of `{MARKER}` found across '
              f'{searched} profile(s) - want at least 2. every assertion in '
              f'this checker would pass vacuously, so this is a failure rather '
              f'than a clean run')
        for problem in problems:
            print(f'  {problem}')
        return 1

    found = []
    for copy in copies:
        extracted, problem = span(copy.lines, *HELPER_SPAN)
        if problem is not None:
            problems.append(f'{copy.where}: the wtclean span {problem}')
            continue
        found.append((copy.where, extracted))

    scratch = tempfile.mkdtemp(prefix='wtclean-spans-')
    driven = []
    try:
        for index, (where, text) in enumerate(found):
            path = os.path.join(scratch, f'span-{index}.sh')
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(text + '\n')
            driven.append((where, drive(where, path, problems)))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {len(found)} copy(ies) of the wtclean span across {searched} '
          f'profile(s), each driven through {len(STATES)} planted state(s) - '
          f'the dry run mutated nothing and predicted the apply\'s two counts '
          f'every time ('
          + ', '.join(f'{where} at {count}' for where, count in driven) + ')')
    return 0


if __name__ == '__main__':
    sys.exit(main())
