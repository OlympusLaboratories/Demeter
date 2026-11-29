#!/usr/bin/env python3
"""Assert review-code's worktree-reached bash fences carry no $(git ...) substitution."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILL = os.path.join('.claude', 'skills', 'review-code', 'SKILL.md')

SUBST = re.compile(r'\$\(\s*git\b')
FENCE = re.compile(r'^```')
BASH_OPEN = re.compile(r'^```bash\s*$')

STEP0 = re.compile(r'^## Step 0: Resolve What You Are Reviewing\b')
STEP1 = re.compile(r'^## Step 1: Gather the Proposed Changes\b')
STEP1B = re.compile(r'^### Step 1b:')
TOP = re.compile(r'^## ')

SCOPE_NOTE = 'cannot be driven from inside a worktree'

RULES = """check-review-code-git-shape.py - the $(git ...) shape in review-code's bash fences.

what it checks, and what each one is written against:

  the unit is the FENCE BODY, never the file. review-code's own prose quotes the
  refused shape by name - it has to, since a reader who cannot see the shape
  cannot recognise it - and four other skills plus two AGENTS.md discuss it at
  length. a file-wide grep for $(git fires on all of that, which is how a
  defence ends up forbidding the explanation instead of the defect. so the
  fences are extracted and the surrounding prose is invisible to the shape check

  TWO slices are checked and a third is treated differently, because
  reachability differs per step and that is the whole of OLY-294's finding:

    Step 0  - runs on EVERY invocation, before the mode is known. it carried
              DEFAULT_BRANCH=$(git symbolic-ref ... | sed ...) twice
    Step 1  - Local mode, which is the mode all three callers land in
              (autopilot 5b, fix-linear 6f, fix-freeform 5e all pass no
              argument). it carried the same pair plus a MERGE_BASE=$(...)
    Step 1b - Incoming mode, reached by no skill. left whole on purpose

  Step 1b may keep its substitutions ONLY while the scope note survives. that
  is the one shape of this check that cannot fire on a correct repo: today the
  note is there and the fences carry two substitutions, so it passes; a later
  change that makes the mode worktree-safe removes both and it passes; and
  deleting the note while leaving the substitutions fails, which is the only
  state that loses the measured reason they are there. the reason is not
  decoration - removing them buys nothing, because the block cd's into the
  review worktree and both cd-before-git and git -C are refused outright for a
  different reason, so a half-fix would read as a completed one

  both slices are bounded at BOTH ends on content this file independently
  requires - Step 0 ends at the Step 1 heading, Step 1 ends at the Step 1b
  heading, Step 1b ends at the next top-level heading - and an unterminated
  slice is an error rather than a silent fall through to end of file. that is
  check-worktree-home-rule.py's rule one level down and
  check-swarm-opt-in-rule.py's shipped defect: an assertion scoped to a slice is
  only as strong as the slice, and a terminator matching nothing widens it to
  everything below

  headings are not looked for inside fences. a bash fence here contains '# the
  full set of proposed changes' style lines in other skills and a '#' at column
  zero inside a fence ended a slice early once already

  the positive half is pinned too, because deleting a command satisfies a
  prohibition. Step 0 must still probe symbolic-ref, must still carry
  'git fetch origin --prune' as a fence OF ITS OWN, and must still test the ref
  with show-ref; Step 1 must still read the merge base and must still write it
  into the diff commands as the <merge base> placeholder. the fetch is the
  interesting one: it was measured to tip the show-ref block over on size with
  the substitutions already gone, so it is the one split this ticket found that
  the ticket itself did not predict

  prose claims are matched over WHITESPACE-NORMALISED text. the refusal message
  wraps across a line break in the shipped file, so the obvious one-line pin
  returns zero matches on text that says exactly the right thing. pinning the
  message rather than a paraphrase is the HOME= precedent - a reader who greps
  the wrong string concludes the refusal is not about them

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile byte-identical modulo the
  transform, and review-code/SKILL.md is on none of its exemption lists - but it
  compares each copy against its COUNTERPART, so the substitution reintroduced
  identically in all three copies is not drift and passes it with every other
  check green. that is the hole this file exists in, the same one
  check-swarm-opt-in-rule.py and check-review-mutation-rule.py were written
  against

  the roster comes from profile_discovery.discover("skills"), the one owner of
  which profiles are real. zero discovered profiles is an error, because that is
  the single state in which every assertion above passes vacuously. the pi
  profile excludes itself - it reaches skills/ through a symlink - and inherits
  the fix through that link
"""


def fail(problems, message):
    problems.append(message)


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            mask[index] = True
            inside = not inside
            continue
        mask[index] = inside
    return mask


def find_one(problems, label, profile, lines, mask, pattern):
    hits = [i for i, line in enumerate(lines)
            if not mask[i] and pattern.match(line)]
    if len(hits) != 1:
        fail(problems, f'{profile}: expected exactly one {label} heading, found {len(hits)}')
        return None
    return hits[0]


def slice_between(problems, profile, label, lines, start, end):
    if end is None or end <= start:
        fail(problems, f'{profile}: the {label} slice is unterminated, so every '
                       f'assertion over it would run to end of file')
        return None
    return lines[start:end]


def bash_fences(region):
    bodies = []
    current = None
    for line in region:
        if current is not None:
            if FENCE.match(line):
                bodies.append('\n'.join(current))
                current = None
            else:
                current.append(line)
            continue
        if BASH_OPEN.match(line):
            current = []
    if current is not None:
        bodies.append('\n'.join(current))
    return bodies


def normalise(region):
    return re.sub(r'\s+', ' ', ' '.join(region))


def assert_no_subst(problems, profile, label, bodies):
    for body in bodies:
        if SUBST.search(body):
            offender = next(line for line in body.splitlines() if SUBST.search(line))
            fail(problems, f'{profile}: {label} carries a $(git ...) command substitution: '
                           f'{offender.strip()!r}. the worktree isolation guard refuses that '
                           f'shape, and this step is reached from inside a worktree on every '
                           f'--branch new run, so the fence would prescribe a command that '
                           f'cannot run where the step runs. read the value in its own call '
                           f'and write it into the next command as a literal')


def assert_present(problems, profile, label, bodies, needle, why):
    if not any(needle in body for body in bodies):
        fail(problems, f'{profile}: {label} no longer carries {needle!r} in any bash fence. '
                       f'{why}')


def check(problems, profile, text):
    lines = text.split('\n')
    mask = fenced_mask(lines)

    start0 = find_one(problems, 'Step 0', profile, lines, mask, STEP0)
    start1 = find_one(problems, 'Step 1', profile, lines, mask, STEP1)
    start1b = find_one(problems, 'Step 1b', profile, lines, mask, STEP1B)
    if start0 is None or start1 is None or start1b is None:
        return

    after1b = next((i for i in range(start1b + 1, len(lines))
                    if not mask[i] and TOP.match(lines[i])), None)

    region0 = slice_between(problems, profile, 'Step 0', lines, start0, start1)
    region1 = slice_between(problems, profile, 'Step 1', lines, start1, start1b)
    region1b = slice_between(problems, profile, 'Step 1b', lines, start1b, after1b)
    if region0 is None or region1 is None or region1b is None:
        return

    fences0 = bash_fences(region0)
    fences1 = bash_fences(region1)
    fences1b = bash_fences(region1b)

    if not fences0:
        fail(problems, f'{profile}: Step 0 has no bash fence, so the shape check over it '
                       f'would pass vacuously')
    if not fences1:
        fail(problems, f'{profile}: Step 1 has no bash fence, so the shape check over it '
                       f'would pass vacuously')

    assert_no_subst(problems, profile, 'Step 0', fences0)
    assert_no_subst(problems, profile, 'Step 1', fences1)

    assert_present(problems, profile, 'Step 0', fences0,
                   'git symbolic-ref refs/remotes/origin/HEAD',
                   'a prohibition is satisfied by deleting the command, so the probe is '
                   'pinned alongside it')
    assert_present(problems, profile, 'Step 0', fences0,
                   'git show-ref --verify --quiet',
                   'Step 0 resolves the mode by testing the ref, and that test is what the '
                   'rest of the skill branches on')
    assert_present(problems, profile, 'Step 1', fences1,
                   'git merge-base HEAD origin/',
                   'Step 1 has to read the merge base before it can write it in')
    assert_present(problems, profile, 'Step 1', fences1,
                   '<merge base>',
                   'shell state does not survive between calls, so the SHA has to reach the '
                   'diff commands as a reader-substituted literal')

    if not any(body.strip() == 'git fetch origin --prune' for body in fences0):
        fail(problems, f'{profile}: Step 0 does not carry "git fetch origin --prune" as a '
                       f'bash fence of its own. measured from inside a worktree, that fetch '
                       f'tips the show-ref block over on size with the substitutions already '
                       f'removed, so it is a second split this step depends on and not a '
                       f'formatting choice')

    prose0 = normalise(region0)
    if 'too complex to verify' not in prose0:
        fail(problems, f'{profile}: Step 0 does not quote the guard\'s refusal message. the '
                       f'message is pinned rather than paraphrased because a reader who greps '
                       f'the wrong string concludes the refusal is not about them')
    if 'on size' not in prose0:
        fail(problems, f'{profile}: Step 0 does not record that the fetch tips the block over '
                       f'on size. without it the next reader folds the fetch back in, which '
                       f'reintroduces the refusal with no substitution present to explain it')

    if any(SUBST.search(body) for body in fences1b):
        if SCOPE_NOTE not in normalise(region1b):
            fail(problems, f'{profile}: Step 1b keeps its $(git ...) substitutions but no '
                           f'longer says why. they are left whole because the block cd\'s into '
                           f'the review worktree and both cd-before-git and git -C are refused '
                           f'for a different reason, so removing them buys nothing and a '
                           f'half-fix reads as a completed one. restore the note, or make the '
                           f'mode worktree-safe and remove the substitutions with it')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('skills')
    if not found:
        print(f'0 problem(s): {vacuous("skills")}')
        return 1

    problems = []
    checked = 0
    for profile in found:
        path = os.path.join(REPO, 'profiles', profile, SKILL)
        if not os.path.isfile(path):
            fail(problems, f'{profile}: no review-code/SKILL.md at {path}, but the profile '
                           f'ships its own .claude/skills')
            continue
        with open(path) as handle:
            text = handle.read()
        check(problems, profile, text)
        checked += 1

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: review-code Step 0 and Step 1 carry no $(git ...) substitution, and Step 1b '
          f'keeps its reason, across {checked} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
