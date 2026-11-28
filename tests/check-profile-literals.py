#!/usr/bin/env python3
"""Refuse a checker that writes the profile roster down instead of deriving it."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(REPO, 'tests')
SELF = os.path.basename(os.path.abspath(__file__))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import names

EXEMPT = {
    'check-transform-derive.py':
        'its WORK and HOME constants name the one work/home pair the transform '
        'is about, which is the subject under test rather than a roster',
    'check-swarm-opt-in-rule.py':
        'it names the pi profile in explanatory prose only; its code derives '
        'the list',
}

RULES = """check-profile-literals.py - no checker writes the profile roster down.

what it checks:

  no file under tests/ contains the name of a profile that exists under
  profiles/, except the files declared exempt below, each with its reason.
  tests/profile_discovery.py is the one owner of the list, and every checker
  asks it for the capability that checker asserts about.

  it reports the number of files scanned and the number of profile names it
  looked for. zero of either is an error - the two states in which it would
  pass vacuously.

what it is written against:

  eleven checkers under tests/ used to carry the same three-name PROFILES
  constant. a fourth profile added under profiles/ was silently outside all of
  them: every path they asserted about still existed, so they kept passing and
  simply stopped covering the new profile. converting them fixed the instances
  and pinned nothing, so a checker written next week with a hardcoded list
  would not be caught - which is the roster failure returning by the only
  route left open to it.

  this is the third time this repo has replaced a hand-maintained roster with
  discovery. shell-checks.yml named every checker as its own step, and the
  paths: filter beside it had two measured holes. the lesson that generalises
  is not about any one list: it is that the answer must not live somewhere a
  human has to remember to edit.

why the names are derived too

  the first version of this file matched one hardcoded prefix, so it caught a
  regression of the roster it was written against and nothing else: a profile
  added under any other name could be written down in a checker with this gate
  still green. reproduced before it shipped - a planted checker naming a
  planted profile passed, the same checker naming an existing one failed. the
  gate against hardcoding was itself hardcoded, which is the defect it exists
  to refuse, so the forbidden set now comes from profile_discovery.names().

  that also means a name is forbidden for exactly as long as the profile
  exists. a profile that is deleted stops being a roster entry worth pinning,
  and a stale reference to it is a different and smaller defect than the one
  this file is for.

what it deliberately does not do:

  it does not try to tell a literal in CODE from one in a comment or a fenced
  block. masking those was considered and rejected as fragile - the slice
  defects recorded in check-swarm-opt-in-rule.py are the argument: a
  terminator that matched nothing fell back to end-of-file, and a shell comment
  inside a fence ended a slice early and dropped every assertion past it. an
  assertion scoped to a slice is only as strong as the slice, so this one is
  not scoped at all.

  a declared exemption is the cost of that simplicity, and it is the pattern
  this repo already uses for TRANSFORM_EXEMPT, PRESENCE_EXEMPT, INLINE_ONLY and
  run-all.sh's HELPERS: a new one is a one-line edit that has to state a
  reason, which is a reviewable event rather than a silent drift.

  an exemption cannot outlive its reason in either direction. one whose file
  has stopped naming a profile is reported, and so is one whose file no longer
  exists - the second was silent at first, because a deleted file is absent
  from the directory listing and so never reached the check, which left the
  entry counted as honoured by the one line claiming to prevent exactly that.
"""


def pattern(found):
    longest = sorted(found, key=len, reverse=True)
    return re.compile(r'\b(?:%s)\b' % '|'.join(re.escape(one) for one in longest))


def scan(path, literal):
    with open(path, encoding='utf-8') as handle:
        lines = handle.read().split('\n')
    return [(n, line.strip()) for n, line in enumerate(lines, 1)
            if literal.search(line)]


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    found = names()
    if not found:
        print('1 problem(s):')
        print('  no profile directory under profiles/, so there is no name to '
              'look for and this check would pass vacuously')
        return 1
    literal = pattern(found)

    present = sorted(name for name in os.listdir(TESTS)
                     if name.endswith(('.py', '.sh')) and name != SELF)
    if not present:
        print('1 problem(s):')
        print('  no .py or .sh file found under tests/, so this check would '
              'pass vacuously')
        return 1

    problems = []
    scanned = 0
    seen = set()
    for name in present:
        path = os.path.join(TESTS, name)
        if not os.path.isfile(path):
            continue
        scanned += 1
        hits = scan(path, literal)
        if name in EXEMPT:
            seen.add(name)
            if not hits:
                problems.append(
                    f'{name}: declared exempt but names no profile; drop it '
                    f'from EXEMPT so the exemption cannot outlive its reason '
                    f'({EXEMPT[name]})')
            continue
        for line, text in hits:
            problems.append(
                f'{name}:{line}: writes a profile name down ({text!r}). ask '
                f'profile_discovery.discover(<capability>) for the list, or '
                f'declare this file in EXEMPT with the reason')

    for name in sorted(set(EXEMPT) - seen):
        problems.append(
            f'{name}: declared exempt but no such file under tests/; drop it '
            f'from EXEMPT so the exemption cannot outlive the file it excused '
            f'({EXEMPT[name]})')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {scanned} file(s) under tests/ scanned against {len(found)} '
          f'profile name(s), {len(EXEMPT)} declared exempt, none else names a '
          f'profile')
    return 0


if __name__ == '__main__':
    sys.exit(main())
