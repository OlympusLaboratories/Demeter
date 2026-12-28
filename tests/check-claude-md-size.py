#!/usr/bin/env python3
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO

BUDGET = 40_000
PRUNE = {'.git', '.cache', 'dist', 'node_modules', 'worktrees'}
RULES_DIR = os.path.join('.claude', 'rules')
FRONTMATTER = re.compile(r'\A---\n(.*?)\n---\n', re.S)
PATTERN = re.compile(r'^\s*-\s*"([^"]+)"\s*$', re.M)
BRACES = re.compile(r'\{([^{}]*)\}')

RULES = f"""tests/check-claude-md-size.py

  every rules file Claude Code loads by itself stays under {BUDGET:,}
  characters: each CLAUDE.md in the repository, and each .md file in a
  .claude/rules/ folder. both are found by walking the tree.

  on a 200K context window Claude Code warns when a file loaded at session
  start passes 40,000 characters, and it cuts a file loaded on demand there, so
  the end of a longer one is never read. the root file reached 342,351 before
  anything measured it, and sat 45 characters under a 100,000 budget when it
  was split.

  a rules file must also be reachable. each one needs a paths: list, each
  pattern in it, after its braces are expanded, must match a file, and the root
  CLAUDE.md must link every rules file and every nested CLAUDE.md outside a
  profile. a pattern is relative to the folder that holds .claude/. a pattern
  that matches nothing is a rule nobody will be shown, and nothing else says so:
  renaming a skill is enough to cause it.

  the root link matters because a shell edit loads no rules file. the table in
  the root file is then the only thing that names it.

  a file over budget fails with its size. move the history into the doc that
  owns the code - for a Conventions bullet, the file docs/conventions-rationale.md
  names - or move the rule to the file that covers its folder.
"""


def rules_files():
    for root, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in PRUNE)
        folder = os.path.relpath(root, REPO)
        for name in sorted(files):
            if name == 'CLAUDE.md' or name.endswith('.md') and folder.endswith(RULES_DIR):
                yield os.path.normpath(os.path.join(folder, name))


def expand(pattern):
    found = BRACES.search(pattern)
    if not found:
        return [pattern]
    return [one for choice in found.group(1).split(',')
            for one in expand(pattern[:found.start()] + choice + pattern[found.end():])]


def path_problems(label, text):
    head = FRONTMATTER.match(text)
    patterns = PATTERN.findall(head.group(1)) if head and 'paths:' in head.group(1) else []
    if not patterns:
        yield f'{label}: no paths: list, so nothing says which files it covers'
    base = os.path.join(REPO, label.split(RULES_DIR)[0])
    for pattern in patterns:
        for one in expand(pattern):
            if not glob.glob(one, root_dir=base, recursive=True, include_hidden=True):
                yield f'{label}: the path {one} matches no file, so it never loads the rules'


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-claude-md-size.py [rules]', file=sys.stderr)
        return 2
    texts = {}
    for label in rules_files():
        with open(os.path.join(REPO, label), encoding='utf-8') as handle:
            texts[label] = handle.read()
    problems = []
    if 'CLAUDE.md' not in texts:
        problems.append('found no CLAUDE.md at the repository root')
    if not any(RULES_DIR in label for label in texts):
        problems.append(f'found no {RULES_DIR}/*.md, so the path checks tested nothing')
    for label, text in texts.items():
        if len(text) > BUDGET:
            problems.append(
                f'{label}: {len(text):,} characters, over the {BUDGET:,} budget. keep the '
                f'rule and move the history into the doc that owns the code, or move the '
                f'rule to the file that covers its folder')
        else:
            print(f'ok  {label}: {len(text):,} of {BUDGET:,}')
        in_rules = RULES_DIR in label
        if in_rules:
            problems.extend(path_problems(label, text))
        if label != 'CLAUDE.md' and (in_rules or '.claude' not in label):
            if f']({label})' not in texts.get('CLAUDE.md', ''):
                problems.append(f'{label}: the root CLAUDE.md does not link it, so a session '
                                f'that edits with a shell command never learns it exists')
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
