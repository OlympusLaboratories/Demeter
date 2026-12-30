#!/usr/bin/env python3
"""Drive wtclean in planted repos: the dry run predicts exactly what the apply destroys."""

import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rc_discovery import (HELPER_SPAN, MARKER, rc_copies, resolve_shells,
                          span)

STALE_DAYS = 90
OLD_DAYS = 200

DRIVE_CONSEQUENCE = 'no planted state below was swept under it'

RUNNER = """set -u
: "${WT_ROOT:=.claude/worktrees}"
: "${WT_STALE_DAYS:=90}"
. "$SPAN"
case "$STATE" in
  blind) lsof() { command lsof "$@"; return 1; }; find() { :; } ;;
  late)
    _wt_absorbed() { checked=1; return 1; }
    _wt_cwds() { printf '%s\\n' "1\t/" "${checked:+$OCCUPANT}"; } ;;
esac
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
  rather than bounded again. each one is extracted, sourced under every shell
  rc_discovery.py names, and driven against planted git repositories - a fresh
  set per shell, since the apply destroys them. for each copy, each shell and
  each planted state:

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
    neither run complains                stderr is empty on both. a sweep that
                                         reaches a self-consistent summary
                                         having complained is the half the two
                                         counts cannot see, and it is the half
                                         the second shell is here for
    a worktree in use is kept            the directory and the branch are both
                                         still there after the apply, both
                                         runs count no worktree, and both print
                                         a line that starts with `skip`, names
                                         the branch and carries the name and
                                         the pid of the process. in every other
                                         state the apply removes the worktree

  the planted states, each a bare remote, a clone, and one worktree on a
  feature branch:

    gone        the branch was pushed and then deleted on the remote. one
                unmerged commit. the observed case. a process stands in a
                sibling directory whose name starts with the worktree's name,
                and it must not keep the worktree
    absorbed    the branch was pushed, squash-merged into the default branch,
                and backdated past the staleness cutoff. the default branch
                already holds its changes by a commit that is not its own
    unmerged    the branch was pushed, never merged, and backdated past the
                cutoff. the default branch does not hold its changes
    keep        the `gone` state, swept with --keep-branches. no branch is
                touched and the count stays zero on both paths
    occupied    the `gone` state, with a process whose working directory is
                the worktree
    nested      the same, with the process in a subdirectory of the worktree
    blind       the `gone` state, with a scan that failed: lsof prints its
                list and exits 1, and find prints nothing. the shell that
                sweeps always has a working directory, so an empty list is a
                failed scan too, and the worktree is kept
    late        the `unmerged` state, with a process that the scan lists only
                after the merge check has run. that check is the slow part of
                the sweep, so a scan ahead of it misses a session that enters
                during it
    escaped     the `gone` state, with a backslash in the worktree's name.
                lsof prints that character in another form, so the comparison
                proves nothing and the worktree is kept

  every sweep runs without /usr/sbin and /sbin on PATH, the bare PATH a hook or
  a timer has. macOS keeps lsof in /usr/sbin, so a scan that needs it on PATH
  fails there and keeps every worktree.

  it reports how many copies it drove, which shells it drove them under, and
  how many states each copy-and-shell pair was driven through.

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
  WT_STALE_DAYS, which the runner supplies. measured again before the second
  shell was added: it also RUNS clean under zsh - every state there was then,
  both runs, counts identical to bash and stderr empty on every one.

why it drives both shells rather than bash alone

  check-worktree-rcs.py parses every region under `bash -n` and `zsh -n`, and
  INSIDE A FUNCTION BODY the two shells catch grammar errors and not
  parameter-expansion errors. that is the class most of this span is written
  in, the pinned regions being function bodies almost end to end. measured by
  planting into the real span, inside wtclean: `${v^^}` and `${!v}` are both
  accepted by `zsh -n` in silence, pass the NON_PORTABLE denylist - whose only
  expansion entry is `${(` - and survive byte-identity when applied to all
  four copies. they then break the three zsh rcs at runtime with nothing
  reporting it.

  running closes it, because the expansion is finally evaluated. both
  mutations exit 1 under zsh with `wtclean:2: bad substitution`.

  THE STATE IS PLANTED PER SHELL, not shared between them. the apply destroys
  it, so one state driven by both shells gives the second only the dry run -
  half the coverage, and the equality between the two runs is the property
  this file is named for. that doubling is the whole cost: 10.8s to 21-24s
  measured, and the suite 86.5s to 108s - the planting scaling with the
  shell rather than dominating it.

why the stderr assertion came with the second shell

  because the two counts cannot see every way the sweep breaks, and which
  ways was settled by mutation rather than by argument. `${v^^}` planted into
  each of eight sites in one copy's span, driven under zsh:

    wtclean's own body       caught by the counts - the summary line is absent
    _wt_list                 caught by the counts
    _wt_default_branch       caught by the counts
    _wt_absorbed             caught by the counts
    _wt_upstream_state       caught by the counts
    _wt_main_root            caught by STDERR ALONE
    wt, wtl                  caught by neither

  `_wt_main_root` is the one the counts cannot reach, and the reason is
  specific rather than general: its failure leaves `root` empty, and `git -C
  ""` is a no-op, so every later `git -C "$root"` runs in the cwd - which is
  already the checkout. the two numbers, the agreement between the two paths
  and the branch's fate all come out identical to a correct run, and the only
  difference anywhere is one stderr line. ONE SITE IS ENOUGH: the question is
  whether a broken sweep can reach a clean summary, and that answers it.

  the planned version of this change asserted nothing new, on the reasoning
  that a broken sweep prints no summary line. that is true of wtclean's own
  body and the table above is what established it is not true in general -
  which is also why the first draft of this paragraph named the wrong two
  sites. it is recorded because a measurement stated from the wrong three
  runs reads exactly like one stated from the right eight.

  that is check-worktree-rcs.py's decision for its parse check, taken for the
  same reason and with the same risk accepted: a shell that chatters on
  legitimate input would be a false positive, loud on its first run and
  naming the text it objected to, where a false negative is the silence this
  checker exists against. stderr is empty today on every copy, every shell,
  every state and both runs - 72 sweep pairs.

  the reach of the driver is narrower than the span and is stated rather than
  implied: it evaluates only what a wtclean sweep calls, so the `wt` and `wtl`
  bodies are defined by the sourcing and never invoked, and `go()` is a region
  of its own that nothing here calls. those stay with the parse check and the
  denylist, so the three mechanisms remain disjoint rather than nested.

what it does not catch

  the wording of any line. the assertions are over the two summary numbers and
  over what git holds afterwards, never over the prose - so a message may be
  reworded freely, which is deliberate, since pinning a line verbatim is how a
  defence ends up forbidding the feature instead of the attack. the one line
  read is the skip of a worktree in use, and only its first word, the branch,
  the process name and the pid. a first draft did carry one text assertion, that a `branch ... deleted` line never sits
  beside a zero count, and it was dropped for two reasons worth keeping: it
  matched the worktree line, whose own reason text reads `branch deleted on
  remote`, and the state-based assertion beside it already proves the same
  thing from git without pinning a word.

  the summary line's two numbers are found by their phase words - `to remove`
  and `to delete` for the preview, `removed` and `deleted` for the apply -
  because the preview and the apply must be told apart. a run whose summary
  line is absent entirely is a failure rather than a skip.

  a shell rc_discovery.py names and PATH does not carry. that is reported as a
  problem rather than skipped, and the shell that is present still drives
  every state - so a box with no zsh exits non-zero naming what it could not
  reach, instead of reporting success for a shell nothing ran.

why the ok line is read off what was swept

  it used to join the RESOLVED list, which is a declaration rather than an
  observation. found by mutation: cutting the driver loop to the first shell
  left the line still claiming `under bash and zsh`, exit 0, with the second
  shell's whole coverage gone - a report asserting from a constant it was
  handed instead of from what it did, which is the defect this repo keeps
  rediscovering one layer up. the shells are collected as they are swept, the
  line names those, and a shell that resolved and then drove nothing is a
  problem of its own.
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
    worktree = os.path.join(tmp, 'work\\tree' if state == 'escaped' else 'worktree')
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

    if state not in ('absorbed', 'unmerged', 'late'):
        git(checkout, 'push', '-q', 'origin', '--delete', branch)
    elif state == 'absorbed':
        git(checkout, 'merge', '-q', '--squash', branch)
        git(checkout, 'commit', '-q', '-m', f'squash in {branch}')
        git(checkout, 'push', '-q', 'origin', 'main')

    return tmp, checkout, worktree, branch


def stand(directory):
    os.makedirs(directory, exist_ok=True)
    return subprocess.Popen(('sleep', '600'), cwd=directory)


def sweep(shell, script, checkout, *args, **stubs):
    environment = dict(os.environ, **stubs)
    environment['SPAN'] = script
    environment['PATH'] = os.pathsep.join(
        entry for entry in os.environ['PATH'].split(os.pathsep)
        if entry not in ('/usr/sbin', '/sbin'))
    environment['WT_STALE_DAYS'] = str(STALE_DAYS)
    environment['GIT_CONFIG_GLOBAL'] = os.path.join(checkout, '.absent-gitconfig')
    environment['GIT_CONFIG_SYSTEM'] = os.path.join(checkout, '.absent-gitconfig')
    done = subprocess.run((shell, '-c', RUNNER, 'wtclean') + args,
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


# state -> (extra arguments, whether the apply deletes the branch, where a process stands)
STATES = (
    ('gone', (), True, 'worktree-sibling'),
    ('absorbed', (), True, None),
    ('unmerged', (), False, None),
    ('keep', ('--keep-branches',), False, None),
    ('occupied', (), False, 'worktree'),
    ('nested', (), False, os.path.join('worktree', 'nested')),
    ('blind', (), False, None),
    ('late', (), False, 'worktree'),
    ('escaped', (), False, None),
)
HELD = ('occupied', 'nested', 'blind', 'late', 'escaped')


def said_nothing(where, state, phase, err, problems):
    """A sweep that complains has failed, whatever its two numbers came out as."""
    complained = err.strip()
    if not complained:
        return
    problems.append(
        f'{where}: the {state!r} {phase} printed to stderr: '
        f'{complained.splitlines()[0]}. a sweep reaching its summary line '
        f'having complained is what the two counts cannot see: measured, a '
        f'bash-only expansion in _wt_main_root fails under zsh and changes '
        f'neither count, both paths still agreeing and the branch still going, '
        f'because `git -C ""` is a no-op and the sweep is already standing in '
        f'the checkout')


def names_the_skip(where, state, phase, output, branch, process, problems):
    lines = [line for line in output.splitlines()
             if line.split()[:2] == ['skip', branch]]
    if not lines:
        problems.append(
            f'{where}: the {state!r} {phase} printed no `skip` line naming '
            f'{branch!r}, so nothing says why the worktree is still there. '
            f'stdout:\n{output}')
    elif process and not {'sleep', str(process.pid)} <= set(
            lines[0].replace(',', ' ').split()):
        problems.append(
            f'{where}: the {state!r} {phase} skipped {branch!r} without the '
            f'name and the pid of the process that holds it, sleep and '
            f'{process.pid}:\n    {lines[0].strip()}')


def drive(where, script, shell, problems):
    driven = 0
    for state, extra, deletes, stands in STATES:
        held = state in HELD
        process = None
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
            occupant = ''
            if stands:
                process = stand(os.path.join(tmp, stands))
                occupant = f'{process.pid}\t{os.path.realpath(worktree)}'
            arguments = ('--no-fetch',) + extra
            out, err, code = sweep(shell, script, checkout, *arguments,
                                   STATE=state, OCCUPANT=occupant)
            said_nothing(where, state, 'dry run', err, problems)
            if held:
                names_the_skip(where, state, 'dry run', out, branch, process,
                               problems)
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

            out, err, code = sweep(shell, script, checkout, *arguments, '-y',
                                   STATE=state, OCCUPANT=occupant)
            said_nothing(where, state, 'apply', err, problems)
            if held:
                names_the_skip(where, state, 'apply', out, branch, process,
                               problems)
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

            if os.path.isdir(worktree) != held:
                problems.append(
                    f'{where}: the {state!r} apply '
                    f'{"removed" if held else "kept"} the worktree, want it '
                    f'{"kept" if held else "removed"}')
            if applied[0] != int(not held):
                problems.append(
                    f'{where}: the {state!r} apply reported {applied[0]} '
                    f'worktree(s) removed, want {int(not held)}:\n    '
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
            if process:
                process.kill()
                process.wait()
            shutil.rmtree(tmp, ignore_errors=True)
    return driven


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == 'rules':
            print(RULES, end='')
            return 0
        print(f'usage: tests/{os.path.basename(__file__)} [rules]')
        return 2

    if not shutil.which('git'):
        print('git is needed to plant the repositories wtclean is driven in')
        return 1

    problems = []
    shells = resolve_shells(problems, DRIVE_CONSEQUENCE)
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
    swept = set()
    try:
        for index, (where, text) in enumerate(found):
            path = os.path.join(scratch, f'span-{index}.sh')
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(text + '\n')
            for shell in shells:
                label = f'{where} under {shell}'
                driven.append((label, drive(label, path, shell, problems)))
                swept.add(shell)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    idle = [shell for shell in shells if shell not in swept]
    if idle:
        problems.append(
            f'{", ".join(idle)} resolved on PATH and then drove no copy at '
            f'all. the line below names the shells it covered, so it is read '
            f'off what was swept rather than off what was resolved - and a '
            f'loop that quietly stops reaching one of them must not be able '
            f'to report success for it')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    covered = [shell for shell in shells if shell in swept]
    print(f'ok: {len(found)} copy(ies) of the wtclean span across {searched} '
          f'profile(s), each driven under {" and ".join(covered)} through '
          f'{len(STATES)} planted state(s) - the dry run mutated nothing, '
          f'predicted the apply\'s two counts and neither run complained '
          f'('
          + ', '.join(f'{where} at {count}' for where, count in driven) + ')')
    return 0


if __name__ == '__main__':
    sys.exit(main())
