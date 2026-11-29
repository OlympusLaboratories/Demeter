#!/usr/bin/env python3
"""Assert review-kludge Step 1 computes no default branch and keeps the measurement saying why."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILL = os.path.join('.claude', 'skills', 'review-kludge', 'SKILL.md')

SUBST = re.compile(r'\$\(\s*git\b|`\s*git\b')
VARIABLE = re.compile(r'DEFAULT_BRANCH')
FENCE = re.compile(r'^```')
SHELL_LANGS = frozenset(['bash', 'sh', 'shell', 'zsh', 'console', ''])

STEP1 = re.compile(r'^## Step 1: Determine the Review Scope\b')
STEP2 = re.compile(r'^## Step 2: Build the Feature Map\b')

REFUSAL = 'too complex to verify that it stays inside the worktree'

RULES = """check-review-kludge-git-shape.py - review-kludge Step 1 resolves no default branch.

what it checks, and what each one is written against:

  THE DELETION IS THE SUBJECT, NOT A SPLIT. Step 1 used to open with a
  three-statement block setting DEFAULT_BRANCH from git symbolic-ref with a
  git branch -r fallback. measured from inside a .claude/worktrees/ worktree,
  against the live guard:

    the three-statement block, verbatim                          refused
    git symbolic-ref ... | sed ...            on its own         RUNS
    git branch -r | grep | head -1 | sed      on its own         RUNS
    the churn fence (git log --numstat | awk | sort | head)      RUNS
    the subjects fence (git log --oneline --no-merges | head)    RUNS

  so the block was the only refused fence in the step. it was DELETED rather
  than split, and that is the one way this file differs from
  check-review-code-git-shape.py: nothing in review-kludge ever read the value.
  the skill reviews the code as it stands and diffs against nothing, so every
  scope it offers is a history window or a set of paths. review-code splits the
  same block because that skill genuinely diffs against the default branch, so
  the value there is load-bearing and has to survive. splitting a dead value
  would have been more text defending dead code

  THE VARIABLE IS PINNED OUT OF THE FENCES, AND THAT IS THE PRECISE PROPERTY.
  the capture shape is pinned beside it as a PROXY and is labelled one - a lone
  capture is measured to run, so $(git ...) is not the guard's trigger and this
  file does not claim it is. what the proxy catches is somebody folding a value
  back between statements, which in practice reintroduces a capture because that
  is how you carry one. but a block can be refused with no capture in it at all,
  so the variable's own name is what the prohibition keys on

  THE MEASUREMENT NOTE MUST SURVIVE, and this is the assertion with no analogue
  in the review-code checker. the note is the whole deliverable of the ticket
  behind this file: the question it answers had already been scoped out of an
  earlier ticket on reachability grounds and left unmeasured, and a reader who
  finds the block absent with no reason recorded re-opens it a third time.
  deleting the note while leaving the deletion in place satisfies every other
  assertion here and reads in review as removing a stale aside

  REACHABILITY IS WHY THIS IS PINNED AT ALL. nothing in the repository invokes
  review-kludge - the only inbound mention is workflow-resume naming it as
  script text to resend - so an earlier ticket left the block alone on exactly
  that ground. hand-invoked is not the same as never-from-a-worktree: a user
  typing /review-kludge mid-fix-run is inside one by construction, because
  --branch new is this machine's default. the step is reached from a worktree by
  the one path nothing in the repo can see

  the prohibitions cover EVERY fence in the slice, whatever its language, on
  check-review-code-git-shape.py's measured precedent - an earlier draft of that
  file opened only on ```bash, so the same shape reintroduced in a ```sh or
  untagged fence passed with the ok line. the non-vacuity check and the positive
  half cover shell fences only, because a renamed fence must not read as a
  deleted command

  the unit is the FENCE BODY, never the file, and never the slice's prose. the
  note quotes `git symbolic-ref` and `git branch -r` as inline code and names
  DEFAULT_BRANCH by name - it has to, since a reader who cannot see what was
  removed cannot tell whether it came back - so both prohibitions would fire on
  the explanation if they were not scoped to fences. that is how a defence ends
  up forbidding the record of the fix

  THE POSITIVE HALF IS PINNED BECAUSE DELETING A COMMAND SATISFIES A
  PROHIBITION. with Step 1's fences gone, 'no fence sets DEFAULT_BRANCH' and 'no
  fence captures git output' both pass on an empty slice, and so does the
  non-vacuity check if it is read as covering the file rather than the slice. so
  the slice must still carry a shell fence, and that fence must still read
  history with git log - which is what the auto-detect path is. the two fences
  are NOT pinned verbatim: they are awk-heavy and legitimately editable, and
  pinning a body forbids every later edit to it

  the slice is bounded at BOTH ends on content this file independently requires
  - Step 1's heading to Step 2's - and an unterminated slice is an error rather
  than a silent fall through to end of file. that is
  check-worktree-home-rule.py's rule one level down and
  check-swarm-opt-in-rule.py's shipped defect: an assertion scoped to a slice is
  only as strong as the slice, and a terminator matching nothing widens it to
  everything below

  headings are not looked for inside fences. a '#' at column zero inside a fence
  ended a slice early once already, and this slice's churn fence carries awk
  comments

  THE MASK IS COMPUTED ONCE, BEFORE BOTH ANCHOR SEARCHES, and that is the
  repair rather than a precaution. check-swarm-opt-in-rule.py and two siblings
  shipped the mask computed one line BELOW the start search, so it guarded the
  terminator and not the anchor: a fenced block quoting an anchor counted as a
  second anchor and failed a repository whose prose was entirely correct. this
  file takes check-review-code-git-shape.py's shape instead - the caller
  computes the mask and both helpers receive it - so the defect is not
  reachable here. it is the SIXTH copy of these helpers in tests/, and the
  durable answer is one slice_at in a shared module, which is owed its own
  ticket and is not this checker's to do

  prose claims are matched over text with blockquote markers stripped and
  whitespace collapsed. the note IS a blockquote and the refusal message wraps
  across a line break in the shipped file, so a one-line pin that left '>' in
  place would return zero matches on text saying exactly the right thing

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile byte-identical modulo the
  transform, and review-kludge/SKILL.md is on none of its exemption lists - the
  three copies are byte-identical, so the transform is a no-op on this file. but
  it compares each copy against its COUNTERPART, so the same revert made
  identically in all three copies is not drift and passes it with every other
  check green. that is the hole this file exists in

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


def fences(region):
    found = []
    lang = None
    current = None
    for line in region:
        if FENCE.match(line):
            if current is None:
                lang = line.strip().strip('`').strip().lower()
                current = []
            else:
                found.append((lang, '\n'.join(current)))
                lang = None
                current = None
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        found.append((lang, '\n'.join(current)))
    return found


def all_bodies(region):
    return [body for _, body in fences(region)]


def shell_bodies(region):
    return [body for lang, body in fences(region) if lang in SHELL_LANGS]


def normalise(region):
    stripped = [re.sub(r'^\s*>\s?', '', line) for line in region]
    return re.sub(r'\s+', ' ', ' '.join(stripped))


def offending_line(body, pattern):
    return next((line for line in body.splitlines() if pattern.search(line)),
                body.strip().replace('\n', ' ')).strip()


def check(problems, profile, text):
    lines = text.split('\n')
    mask = fenced_mask(lines)

    start1 = find_one(problems, 'Step 1', profile, lines, mask, STEP1)
    start2 = find_one(problems, 'Step 2', profile, lines, mask, STEP2)
    if start1 is None or start2 is None:
        return

    region = slice_between(problems, profile, 'Step 1', lines, start1, start2)
    if region is None:
        return

    bodies = all_bodies(region)
    shell = shell_bodies(region)

    if not shell:
        fail(problems, f'{profile}: Step 1 has no shell fence, so every assertion over it '
                       f'would pass vacuously')

    for body in bodies:
        if VARIABLE.search(body):
            fail(problems, f'{profile}: Step 1 sets or reads DEFAULT_BRANCH in a fence: '
                           f'{offending_line(body, VARIABLE)!r}. nothing in this skill '
                           f'consumes a default branch - it reviews the code as it stands and '
                           f'diffs against nothing - and the three-statement block that used '
                           f'to compute one here was measured refused from inside a worktree, '
                           f'which is where a hand-invoked /review-kludge stands mid-fix-run. '
                           f'it was deleted rather than split because the value is dead; do '
                           f'not reinstate it in either shape')

    for body in bodies:
        if SUBST.search(body):
            fail(problems, f'{profile}: Step 1 captures git output in a fence: '
                           f'{offending_line(body, SUBST)!r}. the capture is pinned as a proxy '
                           f'for a value being carried between statements, not as the '
                           f'isolation guard\'s trigger - a lone capture is measured to run. '
                           f'read the value in its own call and write it into the next command '
                           f'as a literal, because shell state does not survive between calls')

    if not any('git log' in body for body in shell):
        fail(problems, f'{profile}: Step 1 no longer reads history with \'git log\' in any '
                       f'shell fence. a prohibition is satisfied by deleting the command, so '
                       f'the auto-detect path is pinned alongside it - both of its fences were '
                       f'measured to run from inside a worktree, so there is no refusal here '
                       f'to justify removing them')

    prose = normalise(region)
    if REFUSAL not in prose:
        fail(problems, f'{profile}: Step 1 no longer quotes the guard\'s refusal message. the '
                       f'deleted block was measured refused from inside a worktree and the '
                       f'message is pinned rather than paraphrased, because a reader who greps '
                       f'the wrong string concludes the refusal is not about them')
    if 'refused' not in prose:
        fail(problems, f'{profile}: Step 1 no longer records that the deleted block was '
                       f'refused. the measurement is this step\'s deliverable: the question '
                       f'was scoped out of an earlier ticket as unmeasured and left open, so a '
                       f'reader who finds the block absent with no reason recorded re-opens it')
    if 'read the value' not in prose:
        fail(problems, f'{profile}: Step 1 no longer records that nothing read the value. that '
                       f'is why the block was deleted rather than split the way review-code '
                       f'Step 0 was, and without it the next reader restores it as a split and '
                       f'reintroduces a dead variable in two fences instead of one')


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
            fail(problems, f'{profile}: no review-kludge/SKILL.md at {path}, but the profile '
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

    print(f'ok: review-kludge Step 1 resolves no default branch and keeps the measurement '
          f'saying why, across {checked} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
