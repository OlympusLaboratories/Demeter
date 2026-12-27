#!/usr/bin/env python3
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import FILES, REPO, discover, vacuous

BUDGET = 75_000
READ_LIMIT = 262_144
ONE_READ = 70_000
CONVENTIONS = 'conventions-'
PRUNE = {'.git', '.claude', 'node_modules', '_vendor', 'dist'}
DOCS = 'docs'
RATIONALE = os.path.join(DOCS, 'rationale')

RULES = f"""tests/check-agents-md-size.py

  every AGENTS.md stays under {BUDGET:,} characters. every .md file under {DOCS}/,
  and every file of any kind in {RATIONALE}/, stays under {READ_LIMIT:,}
  bytes, and under {ONE_READ:,} when its name starts with {CONVENTIONS}.

  the root CLAUDE.md's Context Discovery orders a read of every AGENTS.md from the directory being
  changed up to the root, so each one is paid for on every change in its
  subtree. check-claude-md-size.py capped CLAUDE.md and told the editor to move
  history into the doc that owns the code, and with no cap here that history
  landed in AGENTS.md: skills/AGENTS.md reached 283,346 bytes, past what the
  Read tool returns in one call. the history now lives in {RATIONALE}/ and
  each AGENTS.md keeps its rules and an index. the budget is about twice the
  largest AGENTS.md after that split.

  the {DOCS}/ cap is the Read tool's own limit: a file over {READ_LIMIT:,}
  bytes is refused whole, so an index line pointing into it leads nowhere a
  single read can reach. split the file at a section boundary instead.
  {DOCS}/conventions-rationale.md reached 352,689 bytes, because this check
  looked only at {RATIONALE}/, one folder below it.

  the {CONVENTIONS} files it was split into have the smaller cap, and so has the
  index left in its place. one Read call returns 25,000 tokens by default, and
  that text measured 3.05 bytes a token, so {ONE_READ:,} bytes is one whole read.
  split a full one at a bullet and add its row to the index. five older files
  in {RATIONALE}/ are over that size, so the smaller cap is not for the folder.

  what it covers: every AGENTS.md in the repository outside any .claude
  directory, found by walking the tree; each discovered profile's
  .claude/{FILES['agents']} and .claude/hooks/AGENTS.md; and the {DOCS}/ files
  above, hidden ones included. a linked folder under {DOCS}/ is not entered,
  since it can lead out of the checkout. a file that cannot be read, such as a
  dangling link, fails by name and the rest are still measured. zero AGENTS.md
  files, zero agents profiles or zero files in {RATIONALE}/ is an error,
  since each is a state in which every assertion passes.

  the {DOCS}/ half also runs over a planted tree on every run, and fails when a
  file there gets the wrong answer. no real {CONVENTIONS} file is over the smaller
  limit, so without that tree the limit could go and the suite stay green.
"""


def repo_agents():
    for root, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in PRUNE)
        if 'AGENTS.md' in files and not os.path.islink(os.path.join(root, 'AGENTS.md')):
            yield os.path.relpath(os.path.join(root, 'AGENTS.md'), REPO)


def profile_agents(problems):
    profiles = discover('agents')
    if not profiles:
        problems.append(vacuous('agents'))
    for profile in profiles:
        yield os.path.join('profiles', profile, '.claude', FILES['agents'])
    hooks = discover('hooks')
    if not hooks:
        problems.append(vacuous('hooks'))
    for profile in hooks:
        yield os.path.join('profiles', profile, '.claude', 'hooks', 'AGENTS.md')


def doc_names(root):
    for folder, dirs, files in os.walk(os.path.join(root, DOCS)):
        dirs.sort()
        label = os.path.relpath(folder, root)
        for name in sorted(files):
            if name.endswith('.md') or label == RATIONALE:
                yield os.path.join(label, name)


def docs(root):
    passed, problems = [], []
    names = list(doc_names(root))
    if not any(os.path.dirname(name) == RATIONALE for name in names):
        problems.append(f'{RATIONALE}/ holds no file, so the index lines in every '
                        f'AGENTS.md point at nothing')
    for label in names:
        limit = ONE_READ if os.path.basename(label).startswith(CONVENTIONS) else READ_LIMIT
        try:
            size = os.path.getsize(os.path.join(root, label))
        except OSError as error:
            problems.append(f'{label}: cannot read it ({error.strerror})')
            continue
        if size > limit:
            problems.append(f'{label}: {size:,} bytes, over its limit of {limit:,}. '
                            f'split it at a section or bullet boundary')
        else:
            passed.append(f'{label}: {size:,} of {limit:,} bytes')
    return passed, problems


def plant(root, label, size):
    path = os.path.join(root, label)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as handle:
        handle.truncate(size)


def planted_problems():
    fits = {'docs/rationale/conventions-full.md': ONE_READ,
            'docs/rationale/older.md': ONE_READ + 1,
            'docs/zz-last.md': READ_LIMIT}
    fails = {'docs/conventions-index.md': ONE_READ + 1,
             'docs/rationale/conventions-over.md': ONE_READ + 1,
             'docs/rationale/.hidden.md': READ_LIMIT + 1,
             'docs/rationale/notes.txt': READ_LIMIT + 1,
             'docs/.folder/over.md': READ_LIMIT + 1}
    with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as outside:
        for label, size in {**fits, **fails}.items():
            plant(root, label, size)
        plant(outside, 'over.md', READ_LIMIT + 1)
        os.symlink(outside, os.path.join(root, 'docs/linked'))
        os.symlink('missing.md', os.path.join(root, 'docs/dangling.md'))
        found = [sorted(line.split(':')[0] for line in lines) for lines in docs(root)]
    for kind, got, want in (('passed', found[0], sorted(fits)),
                            ('failed', found[1], sorted([*fails, 'docs/dangling.md']))):
        if got != want:
            yield f'on the planted {DOCS}/ tree, {got} {kind} and {want} should have'


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-agents-md-size.py [rules]', file=sys.stderr)
        return 2
    problems = []
    agents = list(repo_agents()) + list(profile_agents(problems))
    if not agents:
        problems.append('found no AGENTS.md at all')
    for label in agents:
        try:
            with open(os.path.join(REPO, label), encoding='utf-8') as handle:
                size = len(handle.read())
        except OSError as error:
            problems.append(f'{label}: cannot read it ({error.strerror})')
            continue
        if size > BUDGET:
            problems.append(f'{label}: {size:,} characters, over the {BUDGET:,} budget. '
                            f'keep the rule here and move the history into {RATIONALE}/')
        else:
            print(f'ok  {label}: {size:,} of {BUDGET:,}')
    passed, failed = docs(REPO)
    for line in passed:
        print(f'ok  {line}')
    problems += [*failed, *planted_problems()]
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
