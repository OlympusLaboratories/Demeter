#!/usr/bin/env python3
"""Assert review-code's worktree-reached bash fences carry no captured-git-output shape."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILL = os.path.join('.claude', 'skills', 'review-code', 'SKILL.md')

SUBST = re.compile(r'\$\(\s*git\b|`\s*git\b')
UNSAFE = re.compile(r'(?:^|\s)cd\s|git\s+-C\s')
FENCE = re.compile(r'^```')
SHELL_LANGS = frozenset(['bash', 'sh', 'shell', 'zsh', 'console', ''])

STEP0 = re.compile(r'^## Step 0: Resolve What You Are Reviewing\b')
STEP1 = re.compile(r'^## Step 1: Gather the Proposed Changes\b')
STEP1B = re.compile(r'^### Step 1b:')
TOP = re.compile(r'^## ')

SCOPE_NOTE = 'cannot be driven from inside a worktree'

RULES = """check-review-code-git-shape.py - the captured-git-output shape in review-code's fences.

what it checks, and what each one is written against:

  THE PINNED SHAPE IS A PROXY, AND IS LABELLED ONE. the shape pinned here is a
  git call whose output is captured - $(git ...) or the backtick form. that is
  NOT the isolation guard's trigger, and an earlier draft of this file said it
  was. measured from inside a worktree, against the live guard:

    DEFAULT_BRANCH=$(git symbolic-ref ... | sed ...)   alone      RUNS
    X=`git rev-parse HEAD`                             alone      RUNS
    the same assignment plus `; echo "$DEFAULT_BRANCH"`           refused
    git rev-list --count $(git merge-base ...)..origin/main       refused
    the original Step 0 fence, verbatim                          refused
    the original Step 1 fence, verbatim                          refused

  so the guard judges the WHOLE command's static complexity, and a lone capture
  is under the bar. what the proxy is good for is the regression that actually
  threatens these steps: somebody folding the split calls back into one block,
  which in practice reintroduces a capture because that is how you carry a value
  between statements. pinning the real property - one command per fence - is
  refused deliberately: OLY-283 pinned the shape alone for autopilot's recipe
  for the same reason, and the ticket behind this file says in terms not to add
  a one-command-per-fence rule. so the proxy stays and the MESSAGE no longer
  claims it is the mechanism. pinning a proxy is fine; calling it the mechanism
  is what shipped a false claim with a test defending it

  the prohibition covers EVERY fence in the slice, whatever its language, and
  the positive assertions cover shell fences only. an earlier draft opened only
  on ```bash, so the same capture reintroduced in a ```sh or untagged fence
  passed with the ok line - a false negative in a guard, raised independently by
  the forge's reviewer and by the swarm. covering every fence removes the
  dialect list rather than lengthening it, so there is nothing here to go stale.
  the positive half still needs a language, because a renamed fence must not
  read as a deleted command

  the unit is the FENCE BODY, never the file. review-code's own prose quotes the
  refused shape by name - it has to, since a reader who cannot see the shape
  cannot recognise it - and four other skills plus two AGENTS.md discuss it at
  length. a file-wide grep fires on all of that, which is how a defence ends up
  forbidding the explanation instead of the defect

  TWO slices are checked and a third is treated differently, because
  reachability differs per step and that is the whole of OLY-294's finding:

    Step 0  - runs on EVERY invocation, before the mode is known. it carried
              DEFAULT_BRANCH=$(git symbolic-ref ... | sed ...) twice
    Step 1  - Local mode, which is the mode all three callers land in
              (autopilot 5b, fix-linear 6f, fix-freeform 5e all pass no
              argument). it carried the same pair plus a MERGE_BASE=$(...)
    Step 1b - Incoming mode, reached by no skill. left whole on purpose

  Step 1b may keep its captures ONLY while the scope note survives, and the gate
  keys on the note's actual SUBJECT rather than on the capture. the note says
  that mode is unrunnable because the block enters another checkout - cd, or
  git -C - so an earlier draft keyed on the capture alone let somebody remove the
  captures, delete the note, and leave the mode just as unrunnable with no
  explanation. keying on either shape tracks what the note is about. it still
  fires on no correct state: today both are present and it passes, a real fix
  that removes the cd and the captures passes, and deleting the note while
  either remains fails - the only outcome that loses the measured reason

  both slices are bounded at BOTH ends on content this file independently
  requires - Step 0 ends at the Step 1 heading, Step 1 ends at the Step 1b
  heading, Step 1b ends at the next top-level heading - and an unterminated
  slice is an error rather than a silent fall through to end of file. that is
  check-worktree-home-rule.py's rule one level down and
  check-swarm-opt-in-rule.py's shipped defect: an assertion scoped to a slice is
  only as strong as the slice, and a terminator matching nothing widens it to
  everything below

  headings are not looked for inside fences. a '#' at column zero inside a fence
  ended a slice early once already

  the positive half is pinned too, because deleting a command satisfies a
  prohibition. Step 0 must still probe symbolic-ref, must still carry
  'git fetch origin --prune' as a fence OF ITS OWN, and must still test the ref
  with show-ref; Step 1 must still read the merge base and must still write it
  into the diff commands as the <merge base> placeholder. the fetch is the
  interesting one: it was measured to tip the show-ref block over on size with
  the captures already gone, so it is the one split this ticket found that the
  ticket itself did not predict

  prose claims are matched over text with blockquote markers stripped and
  whitespace collapsed. the refusal message wraps across a line break in the
  shipped file, so a one-line pin returns zero matches on text that says exactly
  the right thing; and the Step 1b note is a blockquote, so leaving '>' in place
  made a pure reflow - deleting nothing, rewording nothing - fail a correct repo

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile byte-identical modulo the
  transform, and review-code/SKILL.md is on none of its exemption lists - but it
  compares each copy against its COUNTERPART, so the same edit made identically
  in all three copies is not drift and passes it with every other check green.
  that is the hole this file exists in, the same one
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


def assert_no_capture(problems, profile, label, bodies):
    for body in bodies:
        if not SUBST.search(body):
            continue
        offender = next((line for line in body.splitlines() if SUBST.search(line)),
                        body.strip().replace('\n', ' '))
        fail(problems, f'{profile}: {label} captures git output in a fence: '
                       f'{offender.strip()!r}. this step is reached from inside a worktree on '
                       f'every --branch new run, and the block it would rebuild is refused '
                       f'there as too complex to verify. the capture is pinned as a proxy for '
                       f'that regression, not as the guard\'s trigger: read the value in its '
                       f'own call and write it into the next command as a literal, because '
                       f'shell state does not survive between calls')


def assert_present(problems, profile, label, bodies, needle, why):
    if not any(needle in body for body in bodies):
        fail(problems, f'{profile}: {label} no longer carries {needle!r} in any shell fence. '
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

    shell0 = shell_bodies(region0)
    shell1 = shell_bodies(region1)

    if not shell0:
        fail(problems, f'{profile}: Step 0 has no shell fence, so every assertion over it '
                       f'would pass vacuously')
    if not shell1:
        fail(problems, f'{profile}: Step 1 has no shell fence, so every assertion over it '
                       f'would pass vacuously')

    assert_no_capture(problems, profile, 'Step 0', all_bodies(region0))
    assert_no_capture(problems, profile, 'Step 1', all_bodies(region1))

    assert_present(problems, profile, 'Step 0', shell0,
                   'git symbolic-ref refs/remotes/origin/HEAD',
                   'a prohibition is satisfied by deleting the command, so the probe is '
                   'pinned alongside it')
    assert_present(problems, profile, 'Step 0', shell0,
                   'git show-ref --verify --quiet',
                   'Step 0 resolves the mode by testing the ref, and that test is what the '
                   'rest of the skill branches on')
    assert_present(problems, profile, 'Step 0', shell0,
                   'origin/ stripped',
                   'the deleted NAME="${ARG#origin/}" stripped a leading origin/, so the '
                   'placeholder that replaced it has to name that strip or an '
                   'origin/-prefixed argument falls through to Local mode')
    assert_present(problems, profile, 'Step 1', shell1,
                   'git merge-base HEAD origin/',
                   'Step 1 has to read the merge base before it can write it in')
    assert_present(problems, profile, 'Step 1', shell1,
                   '<merge base>',
                   'shell state does not survive between calls, so the SHA has to reach the '
                   'diff commands as a reader-substituted literal')

    if not any(body.strip() == 'git fetch origin --prune' for body in shell0):
        fail(problems, f'{profile}: Step 0 does not carry "git fetch origin --prune" as a '
                       f'shell fence of its own. measured from inside a worktree, that fetch '
                       f'tips the show-ref block over on size with the captures already '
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
                       f'reintroduces the refusal with no capture present to explain it')

    bodies1b = all_bodies(region1b)
    risky = any(SUBST.search(body) for body in bodies1b)
    enters = any(UNSAFE.search(body) for body in bodies1b)
    if (risky or enters) and SCOPE_NOTE not in normalise(region1b):
        fail(problems, f'{profile}: Step 1b still enters another checkout or captures git '
                       f'output, but no longer says why that is left alone. the note is there '
                       f'because both cd-before-git and git -C are refused from inside a '
                       f'worktree, so removing the captures alone buys nothing and a half-fix '
                       f'reads as a completed one. restore the note, or make the mode '
                       f'worktree-safe and remove both shapes with it')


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

    print(f'ok: review-code Step 0 and Step 1 capture no git output, and Step 1b keeps its '
          f'reason, across {checked} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
