#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

LEAD = r'\*\*Install dependencies without asking\.\*\*'
BARE_INSTALL = re.compile(r"^\*\*Never judge an install by a piped command's exit code\.\*\*")
PARAGRAPH_END = re.compile(r'^\s*$')
NEXT_TOP_LEVEL = re.compile(r'^\S')

SKILLS = (
    ('fix-freeform', re.compile('^' + LEAD), True),
    ('fix-linear', re.compile('^' + LEAD), True),
    ('fix-feedback', re.compile(r'^6\. ' + LEAD), False),
)

FENCE = re.compile(r'^\s*(?:```|~~~)')

BANNED = (
    ('an offer', re.compile(r'\boffer', re.I)),
    ('an approval', re.compile(r'approval', re.I)),
    ('a decline', re.compile(r'declin', re.I)),
    ('a wait for the user', re.compile(r'wait for the user', re.I)),
    ('an --autonomous-only branch', re.compile(r'under `--autonomous`', re.I)),
)
WITHOUT_ASKING = re.compile(r'without asking', re.I)
REAUTH = re.compile(r're-auth gate', re.I)
OLD_OFFER = re.compile(r'offer to (?:run the )?install', re.I)
TABLE_ROW = re.compile(r'^\|.*install dependencies', re.I)

RULES = """check-dependency-install-rule.py -- the dependency install in a fresh
worktree is never a question, in fix-freeform, fix-linear and fix-feedback, in
every discovered profile.

what it is written against

  an autopilot fix run stopped for an hour on "Run `pnpm install` in it?". the
  install is confined to the worktree, deleting the worktree undoes it, and
  lint, tests and type-check need it, so no answer except yes was useful.

why a separate checker

  fix-feedback is on check-transform.py's TRANSFORM_EXEMPT list, so its home
  and work copies are edited by hand and nothing compares them. nothing else
  compares the three skills with each other either.

the slices

  fix-freeform and fix-linear: from the "Install dependencies without asking."
  paragraph to the end of the "Never judge an install by a piped command's
  exit code." paragraph. the end anchor is content this checker requires, so
  the bare-install rule is pinned too. a heading-to-heading slice would reach
  "the plan approval step" later in the same section.

  fix-feedback: Step 2's item 6, from its lead to the next unindented line.

  each start must match exactly once outside fences, and an unterminated slice
  is an error, never a fall back to end-of-file. the fence mask applies to
  the start and the stop search.

what each slice owes

  it says "without asking". fix-freeform and fix-linear also route a failure
  on a dead credential to the re-auth gate.

  it carries no offer, no approval, no decline, no wait for the user, and no
  branch that installs only under `--autonomous`. matched case-insensitively
  over whitespace-normalised text.

file-wide, outside fences

  no "offer to install" anywhere in the skill, and in fix-feedback no row of
  the Autonomous Mode table names the install, because the install is no
  longer a gate that --autonomous relaxes.

the profile list is derived

  profile_discovery.discover('skills'). zero profiles is an error.
"""


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            mask[i] = True
            inside = not inside
            continue
        mask[i] = inside
    return mask


def first_after(lines, mask, start, pattern):
    return next((i for i in range(start, len(lines))
                 if not mask[i] and pattern.match(lines[i])), None)


def install_slice(problems, label, lines, mask, start_re, prose_skill):
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} install passage opener(s) matching '
                        f'{start_re.pattern!r}; expected 1')
        return None
    start = starts[0]
    if not prose_skill:
        stop = first_after(lines, mask, start + 1, NEXT_TOP_LEVEL)
    else:
        bare = first_after(lines, mask, start + 1, BARE_INSTALL)
        if bare is None:
            problems.append(f'{label}: no "Never judge an install by a piped '
                            f"command's exit code.\" paragraph after the install "
                            f'passage, so the bare-install rule is gone and the '
                            f'slice has no far end')
            return None
        stop = first_after(lines, mask, bare + 1, PARAGRAPH_END)
    if stop is None:
        problems.append(f'{label}: the install slice runs to the end of the file')
        return None
    return ' '.join(lines[start:stop])


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  %s' % vacuous('skills'))
        return 1

    problems = []
    checked = 0
    for profile in profiles:
        for skill, start_re, prose_skill in SKILLS:
            label = f'{profile}/{skill}'
            path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                                skill, 'SKILL.md')
            if not os.path.isfile(path):
                problems.append(f'{label}: no SKILL.md at {path}, but it is listed')
                continue
            with open(path, encoding='utf-8') as handle:
                lines = handle.read().split('\n')
            mask = fenced_mask(lines)

            for i, line in enumerate(lines):
                if mask[i]:
                    continue
                if OLD_OFFER.search(line):
                    problems.append(f'{label}: line {i + 1} still offers to install')
                if skill == 'fix-feedback' and TABLE_ROW.match(line):
                    problems.append(f'{label}: line {i + 1} lists the install as a gate '
                                    f'that --autonomous relaxes; it is never a question')

            text = install_slice(problems, label, lines, mask, start_re, prose_skill)
            if text is None:
                continue
            checked += 1
            text = re.sub(r'\s+', ' ', text)
            for name, pattern in BANNED:
                if pattern.search(text):
                    problems.append(f'{label}: the install passage carries {name}, so '
                                    f'a run can stop on a question only yes answers')
            if not WITHOUT_ASKING.search(text):
                problems.append(f'{label}: the install passage does not say it runs '
                                f'without asking')
            if prose_skill and not REAUTH.search(text):
                problems.append(f'{label}: the install passage does not route a dead '
                                f'credential to the re-auth gate')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} install passage(s) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}, {len(SKILLS)} skill(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
