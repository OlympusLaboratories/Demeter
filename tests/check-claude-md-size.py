#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO, discover

LIMIT = 150_000
BUDGET = 100_000

RULES = f"""tests/check-claude-md-size.py

  every CLAUDE.md that Claude Code loads automatically stays under {BUDGET:,}
  characters: the repo-root CLAUDE.md and each profile's .claude/CLAUDE.md.

  Claude Code warns above {LIMIT:,} characters, and every character is paid
  for on every turn of every session. the root file reached 342,351 before
  anything measured it. the budget sits a third below the limit so a file is
  trimmed while trimming is still cheap.

  a file over budget fails with its size and the fix: keep the rule in
  CLAUDE.md and move the history and reasoning into the doc that owns the
  code - docs/conventions-rationale.md for the root Conventions bullets.
"""


def targets():
    yield 'CLAUDE.md', os.path.join(REPO, 'CLAUDE.md')
    for profile in discover('instructions'):
        label = f'profiles/{profile}/.claude/CLAUDE.md'
        yield label, os.path.join(REPO, label)


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-claude-md-size.py [rules]', file=sys.stderr)
        return 2
    problems = []
    checked = 0
    for label, path in targets():
        try:
            with open(path, encoding='utf-8') as handle:
                size = len(handle.read())
        except OSError as error:
            problems.append(f'{label}: cannot read it ({error.strerror})')
            continue
        checked += 1
        if size > BUDGET:
            problems.append(
                f'{label}: {size:,} characters, over the {BUDGET:,} budget '
                f'(Claude Code warns at {LIMIT:,}). keep the rule here and move '
                f'the history and reasoning into the doc that owns the code')
        else:
            print(f'ok  {label}: {size:,} of {BUDGET:,}')
    if checked < 2:
        problems.append(f'checked {checked} file(s); expected the root CLAUDE.md '
                        f'and at least one profile copy')
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
