#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = ('claude-usage', 'codex-usage')
SHARED = ('reading.ts', 'cache.ts', 'pacing.ts', 'format.ts')
PROVIDER = re.compile(r'claude|anthropic|codex|openai|chatgpt', re.IGNORECASE)

RULES = """tests/check-usage-shared.py

  tools/claude-usage and tools/codex-usage carry identical copies of the four
  files that decide who asks for a reading, when, and how a meter looks:
  reading.ts, cache.ts, pacing.ts and format.ts.

  they are copies because TypeScript refuses a source file outside a tool's own
  src/ (TS6059). a fix to one copy that misses the other gives one provider a
  fault the other does not have, so this fails when the copies differ.

  no copy names a provider. a name there means provider behaviour moved into
  the shared half, and the other extension has it too.
"""


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-usage-shared.py [rules]', file=sys.stderr)
        return 2
    problems = []
    for name in SHARED:
        copies = []
        for tool in TOOLS:
            path = f'tools/{tool}/src/{name}'
            try:
                with open(os.path.join(REPO, path), encoding='utf-8') as handle:
                    copies.append(handle.read())
            except OSError as error:
                problems.append(f'{path}: cannot read it ({error.strerror})')
                continue
            for number, line in enumerate(copies[-1].splitlines(), 1):
                if PROVIDER.search(line):
                    problems.append(f'{path}:{number}: names a provider: {line.strip()}')
        if len(set(copies)) > 1:
            problems.append(f'{name}: the copies in {" and ".join(TOOLS)} differ. make them identical')
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    if not problems:
        print(f'ok  {len(SHARED)} shared files are identical in {" and ".join(TOOLS)}')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
