#!/usr/bin/env python3
"""Assert review-code never trims its diff, changes-description sizes its own in bytes, and both collapse duplicate copies."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

FENCE = re.compile(r'^\s*```')
BULLET = re.compile(r'^(\s*)- ')

REVIEW_CODE = os.path.join('.claude', 'skills', 'review-code', 'SKILL.md')
CHANGES_DESC = os.path.join('.claude', 'skills', 'changes-description', 'SKILL.md')

LINE_TRIGGER = re.compile(r'>\s*[\d,]+\s*(?:changed\s+)?lines?\b')
BYTE_TRIGGER = re.compile(r'>\s*[\d,.]+\s*(?:[KMG]i?B|bytes?)\b')

TRIMS = re.compile(r'\[TRUNCATED|\btrim(?:med|s)?\b(?! the diff, summarize)', re.I)
WHOLE_RULE = '**A big change goes in whole.** Never trim the diff'

CACHE_RULE = 'content-addressed over each agent'

SLICES = {
    REVIEW_CODE: (
        'Step 1',
        re.compile(r'^## Step 1: Gather the Proposed Changes\b'),
        re.compile(r'^### Step 1b:'),
    ),
    CHANGES_DESC: (
        'Step 1a',
        re.compile(r'^### 1a\. Gather the diff\b'),
        re.compile(r'^### 1b\. Distill the conversation'),
    ),
}

# Claims every slice owes, as (needle, why it is pinned).
SHARED_CLAIMS = (
    ('check-transform.py',
     'the collapse is only lossless because CI enforces the identity, so a '
     'collapse with no guarantee named is indistinguishable from a guess'),
    ('Take each section from its first `@@` to the end and hash that',
     'the extraction is what makes the hash match at all, and the whole '
     'prescriptive clause is the needle because the sentence ABOVE it names the '
     'header lines to explain the problem: a token search is satisfied by the '
     'explanation with the instruction deleted, which a mutation caught'),
    ('carrying no `@@` at all',
     'a pure rename or a mode change has empty hunk content, so every such '
     'section hashes alike and would collapse into one — the one state in '
     'which this rule loses a file rather than bytes'),
    ('Only the work pair is guaranteed identical',
     'the home copy matches only where the transform is the identity on that '
     'text, so a trio cannot be assumed'),
    ('never `files`',
     'collapsing the name-status list is the one way this costs coverage '
     'rather than bytes; each skill owes its own reason in OWN_CLAIMS'),
    ('on every diff rather than only a big one',
     'the collapse is lossless by CI guarantee and so unconditional, while the '
     'truncation is lossy and so gated — re-gating the collapse on a size is '
     'the one regression that satisfies every other needle here'),
)

# Claims owed by one slice only, keyed by file.
OWN_CLAIMS = {
    REVIEW_CODE: (
        (WHOLE_RULE,
         'an agent trimmed a large diff by hand to save quota, and the review it '
         'got was reported as a review of the whole change'),
        ('[IDENTICAL COPY: <path left out> has the same hunks as <path shown>]',
         'workflow.js reads this exact line, and refuses a diff that leaves a '
         'file out without it'),
        ('reviewedFiles',
         'the mechanical consequence of collapsing `files` here is a scope '
         'filter that drops the omitted copies and still reports full coverage'),
    ),
    CHANGES_DESC: (
        ('wc -c',
         'the byte reading has to be measured rather than estimated, and naming the '
         'command is the difference between a trigger and a feeling'),
        ('eight',
         "this skill's multiplier is its own and differs from its sibling's: "
         'CONTEXT reaches eight prompt sites, not a lens roster'),
        ('only complete inventory of what changed',
         "this skill's reason for never collapsing the name-status list, which "
         'derives no scope filter from it: the list is simply the only record of '
         'what changed that the panel sees. the sibling holds its own, stronger '
         'reason through the reviewedFiles claim above'),
    ),
}

RULES = """check-swarm-payload-rule.py - the swarm skills' diff-payload sizing, per profile.

what it checks, and what each one is written against:

  review-code NEVER TRIMS its diff, for any size. its Step 1 used to carry the
  same size trigger as changes-description, and an agent used that licence to
  hand a large change over with a hand-trimmed diff at scale 1, to save quota.
  so its slice must carry the whole-change rule and must name no changed-line
  trigger, no payload-size trigger, no [TRUNCATED marker and no other trim. the
  collapse of identical copies stays, with the exact line workflow.js reads.
  that workflow.js refuses a diff that is not whole is driven in
  check-swarm-verify-loop.py. the trigger rules below now bind
  changes-description alone, where a trimmed diff costs a description and not
  a review

  the payload trigger is named IN THE SAME BULLET as the line and file counts.
  review-code Step 1 and changes-description Step 1a both decided whether to
  trim the diff they inline into args by changed lines and file count alone, and
  the cost they are protecting against is BYTES in every agent's prompt. on this
  repository the two come apart twice over: a Conventions bullet in a CLAUDE.md
  is a single line of several thousand characters, and a change under profiles/
  lands in three copies CI then enforces are near-identical. measured on two of
  this repository's own documentation changes:

    5 files,  213 lines,  37,352 bytes   (unique content 89% of the payload)
    9 files, 1171 lines, 176,453 bytes   (unique content 77% of the payload)

  every one of those counts is an order of magnitude under >4000 lines and >40
  files, so neither stated trigger fired and a run had to improvise the trim by
  hand at a size the skill treated as small.

  the SAME-BULLET scoping is the load-bearing half rather than fussiness. a
  reversion that deletes the byte clause from the trigger while leaving the
  figure in the paragraph below satisfies a slice-wide grep, reads in review as
  a tidy reflow, and restores exactly the state this file exists against. so the
  bullet carrying the line trigger must carry the byte trigger too, and there
  must be exactly one such bullet - a second one is two triggers that can
  disagree

  THE UNIT IS THE BULLET AND NOT THE PHYSICAL LINE, which is a review
  correction. the first draft required both triggers on one LINE, so a cosmetic
  hard-wrap of that one bullet failed three profiles with a message saying the
  byte trigger was absent - false, it had moved to the continuation line. that
  contradicted this docstring, which argued the scoping as "the same bullet"
  from the start, and the CLAUDE.md bullet claiming a reflow still passes: both
  were true of the reflow actually driven, which reflowed a DIFFERENT paragraph.
  bullet_containing walks back to the bullet marker and forward to the blank
  line, so a wrap in either direction passes while a figure in the paragraph
  below - separated by a blank line - still does not count

  NEITHER THRESHOLD IS PINNED TO A VALUE, also a review correction. the first
  draft matched the literal '4000' and '64KB of diff text', so retuning either
  number failed a wholly correct repository with a message that was factually
  wrong - 'without the payload-size trigger beside it' on a bullet that carried
  one. the property is that a payload-size trigger sits beside a changed-line
  trigger, never that either number is any particular value, so the patterns
  match a digit run plus a unit. that is the gate-that-fires-on-correct-runs
  failure this repo keeps rediscovering, caught before it shipped

  the COLLAPSE is pinned with the three things that decide whether it fires,
  because each was measured and each is a way to ship a rule that never does:

    HASH THE HUNK CONTENT, NEVER THE PER-FILE SECTION. every line above the
    first @@ carries the path, so the two work copies' sections of one edit
    differ in the diff header and in both the ---/+++ lines. a byte-compare of
    the whole section matches NOTHING, so the obvious reading of "collapse
    byte-identical hunks" is a no-op.

    THE PRESCRIPTION SHIPPED AS A NO-OP AND THE REVIEW SWARM CAUGHT IT. the
    first draft said "Strip `index `, `--- ` and `+++ ` and hash what is left",
    which omits the diff header line - the one that carries the path twice.
    reproduced over this change's own diff: 8 sections -> 8 distinct hashes ->
    0 collapsible groups, which is exactly the no-op the paragraph above it
    warns about, and indistinguishable from "nothing was duplicated". the run
    that built the payload collapsed correctly only because its script sliced
    the header off before filtering - behaviour the prose never prescribed.

    THE FIX IS AN EXTRACTION, NOT A LONGER LIST, and that is the whole of why
    the swarm's proposed fix was modified rather than applied. naming the header
    prefixes is a hand-maintained roster: the finding itself noted that
    `new file mode`, `rename from|to` and `similarity index` were already
    missing from it, and git may add more. taking each section from its first @@
    has one owner and excludes every header there will ever be. measured: same 4
    hashes, same two trios.

    A SECTION WITH NO @@ IS NEVER COLLAPSED, which the extraction needs and the
    strip list did not. a pure rename or a mode change has empty hunk content,
    so every such section hashes alike - the one state in which this rule loses
    a FILE rather than bytes, which is strictly worse than the duplication it
    exists to remove.

    the needle is the WHOLE PRESCRIPTIVE CLAUSE rather than the tokens in it,
    and a mutation is what established that: the sentence above the instruction
    names the header lines in order to explain the problem, so searching for
    'index ' and '+++ ' was satisfied by the explanation with the instruction
    deleted, and the mutation that removed it passed under an assertion bearing
    its name

    ONLY THE WORK PAIR IS GUARANTEED IDENTICAL. check-transform.py enforces the
    work pair byte-identical and the home copy as the TRANSFORM of it, so the
    home hunk matches only where the transform is the identity on that text.
    measured both ways on the two diffs above: three identical .claude/CLAUDE.md
    hunks on one, and a home skills/AGENTS.md hunk differing from its work pair
    on the other. a rule that assumes a trio collapses a hunk that is not a
    duplicate, which is the one way this loses information rather than bytes

    COLLAPSE diff ONLY, NEVER files. review-code parses its scope filter and its
    reviewedFiles out of the name-status list, so collapsing that list drops the
    omitted copies out of scope and the run reports full coverage having quietly
    excluded them. changes-description derives no filter and owes the same rule
    for a different reason: there the list is simply the only complete inventory
    of what changed that the panel ever sees.

    THE RULE IS SHARED AND EACH REASON IS PINNED PER SKILL, which is a review
    correction rather than the original design. the first draft pinned the rule
    with one shared needle carrying ONE shared reason - the weaker, inventory
    one - and claimed in this docstring that the two slices were pinned
    separately. they were not, and the docstring described a property the code
    did not have, which is this file's own recorded failure mode arriving in its
    own text. the swarm's reasoning about it was half wrong and that half is
    worth recording: it held that review-code's stronger reason was unprotected
    because 'a different sentence in the same slice' satisfied the reviewedFiles
    claim. measured - reviewedFiles appears EXACTLY ONCE in that slice, in the
    never-files sentence itself, so rewriting that sentence to carry only the
    inventory reason deletes the token and the OWN_CLAIMS pin fails. the real
    gap was changes-description's half, which nothing held, and that is what
    gained a needle

    THE COLLAPSE IS PINNED AS UNCONDITIONAL, which nothing held either. the
    asymmetry the prose spends three sentences on - lossless by CI guarantee and
    so unconditional, against lossy and so gated - is the one property that
    distinguishes this new rule from the truncation that was already there, and
    re-gating the collapse on a diff size satisfies EVERY other needle in this
    file. the suite would go green with the duplication back on every diff under
    the bar, which is the state this change exists to leave behind

  THE NO-PATH-INDIRECTION PARAGRAPH IS PINNED AS SURVIVING, in both files, and
  it is the reversion with the best disguise. hiding the diff behind a path
  removes the whole payload at a stroke, reads in review as the obvious
  simplification of everything above, and silently breaks the resume cache -
  which is content-addressed over each agent's whole prompt, and is exactly what
  makes a branch that moved while paused void the cache instead of replaying
  findings about code that no longer exists. deleting the paragraph that records
  this satisfies every other assertion here. it is matched FILE-WIDE rather than
  in a slice: it is a presence claim over prose nothing else in the file says,
  so a slice buys nothing and would only add a way for the pin to go stale when
  the paragraph legitimately moves between steps

  the trigger search skips FENCED lines. these slices carry the git commands
  that produce the diff, and a fence is where a line trigger would be quoted
  rather than prescribed

  THE FENCE MASK MATCHES AN INDENTED FENCE, a third review correction. the first
  draft anchored the fence pattern at column 0, so a fence indented under a
  bullet never registered and the mask stayed False through its whole body. that
  fails both ways: a fenced example quoting a slice anchor at an indent counts
  as a second heading and refuses a correct repository, and prose inside an
  indented fence satisfies a needle the real instruction no longer carries. both
  slices already carry indented content under bullets, so an indented fence is
  an ordinary future edit rather than a contrived one

  slices are bounded at BOTH ends on content this file independently requires -
  review-code's Step 1 at the Step 1b heading, changes-description's 1a at the
  1b heading - and an unterminated slice is an ERROR rather than a silent fall
  through to end of file. that is check-swarm-opt-in-rule.py's shipped defect:
  an assertion scoped to a slice is only as strong as the slice, and a
  terminator matching nothing widens it to everything below

  the fence mask is computed BEFORE BOTH anchor searches, never only before the
  terminator hunt. that asymmetry shipped in five sibling checkers and made a
  fenced quotation of a start anchor fail a wholly correct repository

  a missing SKILL.md is reported against that profile and the walk CARRIES ON. a
  bare open() would raise FileNotFoundError out of main() where every sibling
  reports a named failure, and discovery keys only on the skills directory
  existing rather than on any file inside it

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile byte-identical modulo the
  transform, and neither of these files is on any of its exemption lists - but
  it compares each copy against its COUNTERPART, so the same deletion made
  identically in all three copies is not drift and passes it with every other
  check green. that is the hole this file exists in

  the roster comes from profile_discovery.discover("skills"), the one owner of
  which profiles are real. zero discovered profiles is an error, because that is
  the single state in which every assertion above passes vacuously. the pi
  profile excludes itself - it reaches skills/ through a symlink - and inherits
  the fix through that link
"""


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


def find_one(problems, profile, rel, label, lines, mask, pattern):
    hits = [i for i, line in enumerate(lines)
            if not mask[i] and pattern.match(line)]
    if len(hits) != 1:
        problems.append(f'{profile}: {rel} has {len(hits)} {label} heading(s); '
                        f'expected exactly 1')
        return None
    return hits[0]


def cut(problems, profile, rel, lines):
    mask = fenced_mask(lines)
    label, opener, closer = SLICES[rel]
    start = find_one(problems, profile, rel, f'{label} opening', lines, mask, opener)
    if start is None:
        return None
    end = find_one(problems, profile, rel, f'{label} closing', lines, mask, closer)
    if end is None:
        return None
    if end <= start:
        problems.append(f'{profile}: {rel} closes the {label} slice at line {end + 1}, '
                        f'before it opens at line {start + 1}')
        return None
    return label, lines[start:end], mask[start:end]


def bullet_containing(region, index):
    start = index
    while start > 0 and not BULLET.match(region[start]) and region[start].strip():
        start -= 1
    opening = BULLET.match(region[start])
    indent = len(opening.group(1)) if opening else 0
    body = [region[start]]
    for line in region[start + 1:]:
        if not line.strip():
            break
        following = BULLET.match(line)
        if following and len(following.group(1)) <= indent:
            break
        body.append(line)
    return ' '.join(body)


def assert_never_trims(problems, profile, rel, label, region, mask):
    for index, line in enumerate(region):
        if mask[index]:
            continue
        for what, pattern in (('a changed-line trigger', LINE_TRIGGER), ('a payload-size trigger', BYTE_TRIGGER),
                              ('a trim', TRIMS)):
            if pattern.search(line):
                problems.append(f'{profile}: {rel} {label} states {what}, and a review never '
                                f'shrinks its diff: {line.strip()[:120]}')


def assert_trigger(problems, profile, rel, label, region, mask):
    hits = [bullet_containing(region, index) for index, line in enumerate(region)
            if not mask[index] and LINE_TRIGGER.search(line)]
    if len(hits) != 1:
        problems.append(
            f'{profile}: {rel} {label} has {len(hits)} non-fence bullet(s) stating a '
            f'changed-line trigger; expected exactly 1. two triggers can disagree '
            f'about the same diff, and none means the bullet this file is about is '
            f'gone')
        return
    if not BYTE_TRIGGER.search(hits[0]):
        problems.append(
            f'{profile}: {rel} {label} states the changed-line trigger without a '
            f'payload-size trigger in the same bullet, so a many-kilobyte diff of '
            f'few lines sails past it. measured here: 213 lines / 37,352 bytes and '
            f'1171 lines / 176,453 bytes, both an order of magnitude under the line '
            f'and file counts. the byte clause must sit in this bullet rather than '
            f'in the prose below it, because a figure in the paragraph satisfies a '
            f'slice-wide grep while the trigger itself has gone. neither threshold '
            f'is pinned to a value — retuning either number is fine, dropping '
            f'either trigger is not')


def assert_claims(problems, profile, rel, label, region, mask, claims):
    prose = ' '.join(line for index, line in enumerate(region) if not mask[index])
    prose = re.sub(r'\s+', ' ', prose)
    for needle, why in claims:
        if re.sub(r'\s+', ' ', needle) in prose:
            continue
        problems.append(f'{profile}: {rel} {label} no longer says {needle!r} — {why}')


def assert_cache_rule(problems, profile, rel, lines):
    whole = re.sub(r'\s+', ' ', ' '.join(lines))
    if CACHE_RULE in whole:
        return
    problems.append(
        f'{profile}: {rel} no longer records that the resume cache is '
        f'{CACHE_RULE}\'s whole prompt. hiding the diff behind a path removes the '
        f'whole payload at a stroke and reads as the obvious simplification of '
        f'every rule above it, and it silently stops the cache noticing a branch '
        f'that moved while paused — so the run replays findings about code that no '
        f'longer exists. this paragraph is the only thing standing in its way')


def main():
    problems = []
    profiles = discover('skills')
    if not profiles:
        print(vacuous('skills'), file=sys.stderr)
        return 1

    checked = 0
    for profile in profiles:
        for rel in (REVIEW_CODE, CHANGES_DESC):
            path = os.path.join(REPO, 'profiles', profile, rel)
            try:
                lines = open(path, encoding='utf-8').read().splitlines()
            except OSError as exc:
                problems.append(f'{profile}: cannot read {rel} ({exc.strerror}), but the '
                                f'profile ships a skills directory, so this file is owed')
                continue
            checked += 1
            assert_cache_rule(problems, profile, rel, lines)
            got = cut(problems, profile, rel, lines)
            if got is None:
                continue
            label, region, mask = got
            check = assert_never_trims if rel == REVIEW_CODE else assert_trigger
            check(problems, profile, rel, label, region, mask)
            assert_claims(problems, profile, rel, label, region, mask, SHARED_CLAIMS)
            assert_claims(problems, profile, rel, label, region, mask, OWN_CLAIMS[rel])

    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f'{len(problems)} problem(s)', file=sys.stderr)
        return 1

    print(f'ok: review-code never trims, changes-description has its payload trigger, and the duplicate-copy collapse is prescribed in '
          f'{checked} skill file(s) across {len(profiles)} profile(s) '
          f'({", ".join(profiles)})')
    return 0


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        sys.exit(0)
    sys.exit(main())
