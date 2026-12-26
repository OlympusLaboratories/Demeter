#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

LOOP = 'skills/autopilot/review-loop.md'
MERGE = 'skills/autopilot/merge.md'
RULES_DOC = 'profiles/.claude/rules/runs.md'

FACTS_START = re.compile(r'^Two facts that look like failures and are not:')
FACTS_END = re.compile(r'^\*\*Cap the loop at')
VERDICT_START = re.compile(r'^### Re-read the verdict here, as late as possible\b')
HEADING = re.compile(r'^#')
FENCE = re.compile(r'^\s*```')

REVOKES = re.compile(r'a push revokes approval', re.I)
RULES_BULLET = re.compile(r"^- \*\*A review's `commit_sha` is not the commit the verdict "
                         r"was given on\b")

RULES = """
tests/check-verdict-provenance-rule.py

  a review's commit_sha reads as the commit its verdict was given on and is
  not it. the field sits in the review listing beside the fields that ARE
  authoritative, so a run reaching for it to tell a fresh verdict from a
  carried-forward one gets a confident answer that happens to be right - it
  names the head, and the head is what was going to be merged - so the check
  passes for the wrong reason and keeps passing. this checker pins the prose
  that records the trap and names the observable, in every profile.

what the Step 6 two-facts block owes, in every profile

  it does NOT say "a push revokes approval". that sentence shipped as one of
  two facts that look like failures and are not, and the first half is FALSE
  wherever the default branch carries no stale-review rule - measured here,
  the default branch is unprotected, so an approval is never dismissed on a
  push. it sat under a heading promising reassurance, which is the one place a
  false sentence does the most damage: a run meeting the opposite behaviour
  had been told not to worry about an approval that was still sitting there
  looking like consent for a tree nobody had assessed.

  the sentence is refused ANYWHERE in the block, case-insensitively, and the
  prose deliberately does not quote it. check-swarm-opt-in-rule.py records why
  the other order fails: a guard narrowed to exempt a citation exempts the
  reversion too, and a guard written for a case that was never in danger is
  not free. if a later reader wants the old wording on the record, the place
  for it is the rationale doc this bullet points at, not the block the guard
  covers.

  it keeps the half that is TRUE - the push re-triggers the review - and says
  that whether the approval also goes is the repository's own setting. both
  are pinned, because deleting a sentence satisfies a prohibition: a block
  stripped back to nothing would pass the refusal above and lose the fact the
  loop depends on.

  it points the reader at what to read instead. a correction that removes a
  false reassurance and leaves no move in its place is the shape the re-auth
  gate was written against, so the block names the late verdict read by its
  own section title.

what the Step 9 verdict section owes, in every profile

  it names commit_sha and denies that the field is provenance. the measurement
  is in the prose rather than here, three intervals of it, because a reader
  who is told only "do not use this field" has been given a prohibition with
  no reason attached and nothing to calibrate on.

  it names head_sha and says the comparison settles nothing. this is the
  load-bearing half and the one a narrower fix would have lost: the obvious
  check is commit_sha against head_sha, and it is WORSE than no check, because
  the match holds for a verdict that moved exactly as readily as for one that
  did not. a section that named the trap and stopped there would leave that
  comparison looking like the move to make.

  it names the check listing as head-scoped and calls the green review job
  per-commit EVIDENCE. that is the observable, and it is a fact about this
  repository's own adapter rather than a belief about the forge: the listing
  resolves the head itself and then asks for the checks recorded against that
  commit.

  it names review_id and submitted_at together, as the fields that do not
  move. they are the discriminator, and naming only the check conclusion would
  leave a run unable to age a verdict at all.

  it states the limit: nothing observable proves a RE-approval where the
  default branch has no stale-review rule. "cannot observe is not success" is
  this repository's own rule, and a section that supplied an observable
  without its ceiling is how the manufactured confidence gets back in.

what the rules file for fix runs owes

  exactly one invariant bullet, naming commit_sha and pr-checks. one copy, so
  a deletion there is an ordinary single-file diff a reviewer sees - the
  assertion is here because the three profile copies can be edited while this
  one is dropped, and then the invariant list no longer carries the rule its
  own rationale doc explains.

slice boundaries, masked at both ends

  an assertion scoped to a slice is only as strong as the slice, and NEITHER
  END is looked for inside a fenced block - a shell comment in a ``` fence
  matches HEADING and would end a slice early, dropping every assertion past
  it, while a fenced quotation of an anchor would count as a second anchor and
  fail a repository whose prose is entirely correct. OLY-316 repaired that in
  three sibling checkers; this one is written with it from the start.

  the Step 6 block terminates on its OWN next paragraph, and that terminator
  is independently required to exist exactly once. a terminator that matches
  nothing is the failure the siblings recorded, so HEADING is kept in the
  tuple as a backstop and the find_one above it is what reports a terminator
  that went missing rather than letting the block widen in silence.

  the helpers are copied from check-serialized-merge-rule.py rather than
  shared. that file's own notes say the real answer is one slice_at in a
  shared module instead of several copies, and it is right; extracting it is a
  change across five checkers and does not belong in a documentation fix.

why a separate checker at all

  check-transform.py compares each file against its COUNTERPART ACROSS
  PROFILES, so a clause reworded identically in all three profiles is not
  drift and passes every existing check. the Step 6 half is the reversion with
  the best disguise: restoring a sentence that reads as reassurance looks in
  review like a tidy simplification, and what it reinstates is a false fact.

  the profile list is derived, not written down: discover("skills") answers
  it, every assertion here being about autopilot's review-loop.md, which holds
  Step 6, and its merge.md, which holds Step 9. zero
  discovered profiles is an error, that being the state in which every
  assertion above would pass vacuously.

what it deliberately does not check

  the adapter. the forge owns commit_sha and the adapter passes it through
  with no derivation, so there is nothing there to assert and a derived
  substitute would be this repo inventing provenance it cannot verify.

  whether a run obeyed any of it. nothing reachable from a test observes which
  field a run read before a merge, so this pins what the prose instructs.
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
        problems.append(f'{label}: no file at {path}')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def find_one(problems, label, what, lines, start_re):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    return starts[0]


def slice_from(problems, label, what, lines, start, end_res):
    mask = fenced_mask(lines)
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return '\n'.join(lines[start:i])
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def flat(text):
    return re.sub(r'\s+', ' ', text)


def want(problems, label, what, text, pattern, why):
    if not re.search(pattern, flat(text), re.I):
        problems.append(f'{label}: the {what} section does not {why}')


def check_facts_block(problems, label, lines, start):
    block = slice_from(problems, label, 'Step 6 two-facts', lines, start,
                       (FACTS_END, HEADING))
    if block is None:
        return 0

    if REVOKES.search(flat(block)):
        problems.append(
            f'{label}: the Step 6 two-facts block says "a push revokes approval". '
            f'that is false wherever the default branch carries no stale-review '
            f'rule - measured here, the default branch is unprotected, so an '
            f'approval is never dismissed on a push and survives it looking like '
            f'consent for a tree nobody assessed. the block promises reassurance, '
            f'which is the worst place for it')

    want(problems, label, 'Step 6 two-facts', block,
         r're-triggers the review',
         'keep the half that is true, that a push re-triggers the review - '
         'deleting a sentence satisfies the refusal above and loses the fact '
         'the review loop depends on')
    want(problems, label, 'Step 6 two-facts', block,
         r"revokes the approval is the repository's own setting",
         'say that whether the approval also goes is the repository\'s own '
         'setting, which is the correction rather than a softening of it')
    want(problems, label, 'Step 6 two-facts', block,
         r'stale-review rule',
         'name the stale-review rule as the thing that decides it, so a reader '
         'on a repository that has one is not told the opposite')
    want(problems, label, 'Step 6 two-facts', block,
         r'Re-read the verdict here, as late as possible',
         'point at the late verdict read as what to read instead; a correction '
         'that removes a false reassurance and leaves no move in its place is '
         'the shape the re-auth gate was written against')
    return 1


def check_verdict_section(problems, label, lines, start):
    section = slice_from(problems, label, 'Step 9 verdict', lines, start,
                         (HEADING,))
    if section is None:
        return 0

    want(problems, label, 'Step 9 verdict', section,
         r'`commit_sha`',
         'name the commit_sha field, which is the one that reads as provenance')
    want(problems, label, 'Step 9 verdict', section,
         r'is not provenance',
         'deny that the field is provenance, rather than leaving a reader to '
         'infer it from a measurement')
    want(problems, label, 'Step 9 verdict', section,
         r'`head_sha`',
         'name head_sha, so the comparison a reader would otherwise reach for '
         'is addressed rather than left looking like the move to make')
    want(problems, label, 'Step 9 verdict', section,
         r'settles nothing',
         'say that comparing the two settles nothing - that check is worse '
         'than none, the match holding for a verdict that moved exactly as '
         'readily as for one that did not')
    want(problems, label, 'Step 9 verdict', section,
         r'check-listing subcommand',
         'name the check listing as the subcommand that resolves the head '
         'itself, which is what makes it per-commit by construction')
    want(problems, label, 'Step 9 verdict', section,
         r'per-commit evidence',
         'call the green review job per-commit evidence, which is the '
         'observable and the half worth more than the trap')
    want(problems, label, 'Step 9 verdict', section,
         r'`review_id`[^`]{0,60}`submitted_at`',
         'name review_id and submitted_at together as the fields that do not '
         'move, which is the discriminator a run ages a verdict with')
    want(problems, label, 'Step 9 verdict', section,
         r'nothing observable proves the reviewer',
         'state the ceiling - nothing observable proves a re-approval where '
         'the default branch has no stale-review rule, and "cannot observe is '
         'not success" is this repository\'s own rule')
    return 1


def check_rules_doc(problems):
    label = RULES_DOC
    lines = read_lines(problems, label, os.path.join(REPO, RULES_DOC))
    if lines is None:
        return 0
    at = find_one(problems, label, 'commit_sha invariant bullet(s)', lines,
                  RULES_BULLET)
    if at is None:
        return 0
    bullet = flat(lines[at])
    for pattern, why in ((r'`commit_sha`', 'name commit_sha'),
                         (r'`pr-checks`', 'name pr-checks as the observable')):
        if not re.search(pattern, bullet, re.I):
            problems.append(f'{label}: the commit_sha invariant bullet does not '
                            f'{why}')
    return 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES.strip())
        return 0

    problems = []
    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  ' + vacuous('skills'))
        return 1

    checked = check_rules_doc(problems)
    for profile in profiles:
        label = f'{profile}/{LOOP}'
        lines = read_lines(problems, label,
                           os.path.join(REPO, 'profiles', profile, '.claude', LOOP))
        if lines is not None:
            find_one(problems, label, '"Cap the loop" terminator(s)', lines, FACTS_END)
            facts_at = find_one(problems, label, '"Two facts that look like failures" '
                                'line(s)', lines, FACTS_START)
            if facts_at is not None:
                checked += check_facts_block(problems, label, lines, facts_at)
        label = f'{profile}/{MERGE}'
        lines = read_lines(problems, label,
                           os.path.join(REPO, 'profiles', profile, '.claude', MERGE))
        if lines is not None:
            verdict_at = find_one(problems, label, '"Re-read the verdict here" '
                                  'heading(s)', lines, VERDICT_START)
            if verdict_at is not None:
                checked += check_verdict_section(problems, label, lines, verdict_at)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} section(s) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
