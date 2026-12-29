#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

STEP_5_START = re.compile(r'^## Step 5:')
NEXT = re.compile(r'^## Next\s*$')
FENCE = re.compile(r'^\s*```')

PROHIBITION = re.compile(
    r'never\s+let\s+the\s+monitor\'s\s+working\s+directory\s+be\s+a\s+path\s+'
    r'this\s+run\s+can\s+delete', re.I)
HARNESS_PWD = re.compile(r'trailing\s+`pwd`', re.I)
INSIDE_BY_CONSTRUCTION = re.compile(r'inside\s+that\s+worktree\s+by\s+construction', re.I)

WATCH_CALL = re.compile(r'forge-watch/watch\.sh')
CD_PREFIX = re.compile(r'^\s*cd\s+(\S+)\s+&&')
REPO_FLAG = re.compile(r'--repo\b')
CHECKLIST_FLAG = re.compile(r'--checklist\b')
RECONCILE_CWD = re.compile(r'resolves\s+the\s+repository\s+from\s+\*\*its\s+own\s+working\s+'
                           r'directory\*\*', re.I)

NO_GIT_REASON = re.compile(r'accepted\s+because\s+it\s+names\s+no\s+`git`', re.I)
NOT_GENERAL = re.compile(r'not\s+read\s+that\s+as\s+the\s+guard\s+permitting\s+`cd`\s+'
                         r'generally', re.I)
REFUSED_COUNTERFACTUAL = re.compile(
    r'`cd\s+<the\s+shared\s+checkout>\s+&&\s+git\s+status`\s+is\s+refused', re.I)
OUTSIDE_EVERY_REPO = re.compile(
    r'outside\s+every\s+repository\s+rather\s+than\s+to\s+the\s+main\s+checkout', re.I)

FALLBACK_ORDERING = re.compile(r'`TaskStop`[^.]{0,200}?before\s+`ExitWorktree`', re.S)
WARNING_RETAINED = re.compile(r'outlives\s+the\s+merge', re.I)

SHARED_CHECKOUT_PATHS = (
    re.compile(r'^~?/?Users/[^/]+/[A-Za-z0-9_.-]+/?$'),
    re.compile(r'^\$?\{?REPO_ROOT\}?$', re.I),
)

RULES = """check-watcher-cwd-rule.py -- autopilot Step 5 names a route a run can take.

Step 5's last rule forbids the monitor's working directory from being a path
the run can delete. on a --branch new run -- this machine's default -- the
session IS inside that worktree when Step 5 runs: Step 2e enters it and
nothing leaves until Step 10d. so the rule prohibited the only state
available and named no way out, which is the OLY-283 / OLY-295 shape a step
with no runnable form prescribes nothing.

what was measured, from inside a worktree, and what each reading buys

  cd /tmp && watch.sh ... | grep ...          ACCEPTED (REVIEW, TERMINAL merged)
  cd <main checkout> && watch.sh ... | grep   ACCEPTED
  cd /tmp && git status                       ACCEPTED (git errors; not refused)
  cd <main checkout> && git status            REFUSED

so the isolation guard's cd refusal is scoped to a command that changes
directory before running git, and the recipe names none. watch.sh reads git
inside itself and still runs, because the guard reads the command and not the
script. the two accepted cd targets come apart on exactly that clause,
which is why the prescription is a path outside every repository rather than
the main checkout: only one of them survives a watcher command that later
grows a git call. the ticket comment suggested the main checkout was
"arguably better"; the measurement says the opposite.

what this checker asserts, inside the Step 5 slice

  1. the prohibition survives. the reversion with the best disguise is
     deleting it as a tidy simplification -- that satisfies every other
     assertion here and loses the warning, which is still correct for a
     watcher armed on something outliving the merge.
  2. the watch.sh fence body opens with a cd to a path outside the worktree.
     deleting the prefix restores the unrunnable state and passes everything
     else, so this is the assertion with teeth. the unit is the FENCE BODY
     rather than the slice, because the prose necessarily quotes the shapes
     it discusses -- a slice-wide search for `cd ` fires on the explanation
     as well as on the recipe, which is how a defence ends up forbidding the
     feature it was written to protect.
  3. the reason is attached: acceptance depends on the command naming no
     git, the refused counterfactual is named beside it, and the slice says
     outright not to read it as the guard permitting cd generally. the
     ticket comment asks for this by name -- "the next person to add a git
     call to watch.sh needs that written down" -- and without it the next
     reader generalises an acceptance that does not generalise.
  4. the slice does not tell a run to cd to the shared checkout, that being
     the measured trap rather than a style preference.
  5. the ordering fallback survives, for a watcher that genuinely cannot
     move, and so does the retained warning.

why a checker is owed

profiles/check-transform.py compares each copy against its COUNTERPART
across profiles, so an identical reword in all three is not drift and passes
every existing check. no checker slices Step 5 today; tests/check-forge-
watch.sh reads the suggested Monitor filter out of the watcher's README,
which is the nearest existing seam and is about the filter rather than about
where the watcher runs.

slice discipline, inherited from check-swarm-opt-in-rule.py's shipped defects

  a terminator is never allowed to be MISSING: a slice that reaches end of
  file would widen to unrelated prose and its assertions could be satisfied
  by anything further down. terminators are not looked for inside fenced
  blocks, since a shell comment in a fence matches a heading pattern and
  ends a slice early, dropping every assertion past it.

the --repo assertion, and why it is in this checker rather than a new one

the cd prefix this checker exists to require is what BROKE the derivation it
now also guards. run-checklist.py resolved `repo = args.repo or os.getcwd()`
(a stage's recorded path now sits between the two), and watch.sh called reconcile with no --repo -- so the cd pointed reconcile at
/tmp, branch_commits() found no ref, and `commit` and `implement` stayed
pending for a whole run while reconcile exited 0 printing `unchanged:`. found
by the Step 9 base-check agent, then measured three ways: from the worktree
`(commit=done, implement=done)`, from /tmp `unchanged:`, from /tmp with --repo
`(commit=done, implement=done)` again.

so the fence assertion is conditional rather than absolute: --repo is required
only when the recipe passes --checklist. a watch syncing no checklist uses it
for one thing, comparing the forge's head with the local branch, and a watch on
a branch that no checkout here holds has no path to give. pinning it unconditionally is
how a defence ends up forbidding a correct recipe.

zero discovered profiles is an error: that is the one state in which every
assertion above would pass vacuously. a profile shipping skills but no
autopilot/watch.md is reported against that profile and the loop carries on,
rather than raising out of main() where every sibling reports a named
failure.
"""


def fenced_mask(lines):
    mask = []
    inside = False
    for line in lines:
        if FENCE.match(line):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def read_lines(problems, label, path):
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}, but the profile ships '
                        f'.claude/skills')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def slice_at(problems, label, what, lines, start_re, end_res):
    starts = [i for i, line in enumerate(lines) if start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    start = starts[0]
    mask = fenced_mask(lines)
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return lines[start:i]
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def fence_bodies(lines):
    bodies = []
    current = None
    for line in lines:
        if FENCE.match(line):
            if current is None:
                current = []
            else:
                bodies.append(current)
                current = None
            continue
        if current is not None:
            current.append(line)
    return bodies


def watcher_fence(problems, label, section):
    bodies = [body for body in fence_bodies(section)
              if any(WATCH_CALL.search(line) for line in body)]
    if len(bodies) != 1:
        problems.append(f'{label}: {len(bodies)} fenced block(s) in Step 5 invoke '
                        f'forge-watch/watch.sh; expected exactly 1 — the recipe is '
                        f'where the route is prescribed, and two of them can '
                        f'disagree')
        return None
    return bodies[0]


def check_autopilot(problems, profile):
    label = f'{profile}/autopilot Step 5'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'autopilot', 'watch.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False

    section = slice_at(problems, label, '"Step 5:" heading(s)', lines,
                       STEP_5_START, (NEXT,))
    if section is None:
        return False
    prose = '\n'.join(line for line, masked
                      in zip(section, fenced_mask(section)) if not masked)

    if not PROHIBITION.search(prose):
        problems.append(f'{label}: the prohibition on the monitor\'s working '
                        f'directory is gone; deleting it reads as a tidy '
                        f'simplification and loses the warning, which is still '
                        f'correct for a watcher armed on something outliving the '
                        f'merge')
    if not HARNESS_PWD.search(prose):
        problems.append(f'{label}: the prohibition no longer names the failure it '
                        f'is about (the harness\'s trailing `pwd`), so a reader '
                        f'cannot tell which watchers it bites')
    if not INSIDE_BY_CONSTRUCTION.search(prose):
        problems.append(f'{label}: the slice no longer says a --branch new run is '
                        f'inside the worktree by construction, which is why the '
                        f'rule needed a route rather than only a prohibition')

    body = watcher_fence(problems, label, section)
    if body is not None:
        first = next((line for line in body if line.strip()), '')
        match = CD_PREFIX.match(first)
        if match is None:
            problems.append(f'{label}: the watch.sh recipe does not open with a '
                            f'`cd <path> &&` prefix, so it arms the monitor in the '
                            f'worktree Step 10d reclaims — the exact state the '
                            f'prohibition above forbids')
        else:
            target = match.group(1)
            if any(bad.match(target) for bad in SHARED_CHECKOUT_PATHS):
                problems.append(f'{label}: the watch.sh recipe cds to {target}, '
                                f'which reads as the shared checkout; measured, '
                                f'`cd <shared checkout> && git status` is refused, '
                                f'so that target does not survive a watcher '
                                f'command gaining a git call')
        joined = ' '.join(body)
        if CHECKLIST_FLAG.search(joined) and not REPO_FLAG.search(joined):
            problems.append(f'{label}: the watch.sh recipe passes --checklist with a '
                            f'`cd` prefix and no --repo, so reconcile resolves the '
                            f'repository from its own working directory and reads the '
                            f'cd target instead of the checkout — measured, `commit` '
                            f'and `implement` then stay pending for the whole run '
                            f'while reconcile still exits 0 printing `unchanged:`')

    if not NO_GIT_REASON.search(prose):
        problems.append(f'{label}: the slice does not say the command is accepted '
                        f'because it names no `git`, so the next reader takes the '
                        f'acceptance as general — the over-reading this change was '
                        f'written against')
    if not REFUSED_COUNTERFACTUAL.search(prose):
        problems.append(f'{label}: the refused counterfactual (`cd <the shared '
                        f'checkout> && git status`) is not named, so the reason '
                        f'above rests on nothing a reader can check')
    if not NOT_GENERAL.search(prose):
        problems.append(f'{label}: the slice does not warn against reading the '
                        f'guard as permitting `cd` generally; the ticket comment '
                        f'asks for that by name, for whoever next adds a git call '
                        f'to watch.sh')
    if not OUTSIDE_EVERY_REPO.search(prose):
        problems.append(f'{label}: the slice does not prescribe a path outside '
                        f'every repository over the main checkout; both are '
                        f'accepted today and only one survives a watcher command '
                        f'that grows a git call')

    if not RECONCILE_CWD.search(prose):
        problems.append(f'{label}: the slice does not say reconcile resolves the '
                        f'repository from its own working directory, which is the '
                        f'reason --repo is required beside the `cd` rather than '
                        f'optional — without it a reader drops the flag as noise')

    if not FALLBACK_ORDERING.search(prose):
        problems.append(f'{label}: the ordering fallback (`TaskStop` before '
                        f'`ExitWorktree`) is gone, leaving a watcher that cannot '
                        f'move with no route at all')
    if not WARNING_RETAINED.search(prose):
        problems.append(f'{label}: the slice no longer keeps the prohibition in '
                        f'force for a watcher armed on something that outlives '
                        f'the merge, which is the case it was written against')
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    skills = discover('skills')
    if not skills:
        print('1 problem(s):')
        print(f'  {vacuous("skills")}')
        return 1

    problems = []
    checked = 0
    for profile in skills:
        if check_autopilot(problems, profile):
            checked += 1

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: Step 5 checked in {checked} of {len(skills)} discovered '
          f'profile(s): {", ".join(skills)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
