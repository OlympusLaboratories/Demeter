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
    ('fix-freeform', 'worktree.md', re.compile('^' + LEAD), True),
    ('fix-linear', 'worktree.md', re.compile('^' + LEAD), True),
    ('fix-feedback', 'SKILL.md', re.compile(r'^6\. ' + LEAD), False),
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
MISE_TRUST = re.compile(r'mise trust')
NOT_TRUSTED = re.compile(r'are not trusted')

PROMPT_BRIEF = re.compile(r'^- It reports a credential failure')
EXECUTOR_BRIEF = re.compile(r'^- The implementer keeps every `judgement` step\.')
BRIEFS = {
    'fix-freeform': (('plan.md', PROMPT_BRIEF), ('build.md', EXECUTOR_BRIEF)),
    'fix-linear': (('plan.md', PROMPT_BRIEF), ('build.md', EXECUTOR_BRIEF)),
    'fix-feedback': (('SKILL.md', re.compile(r'^1\. Make the code changes through the implementer agent\.')),),
}

RULES = """check-dependency-install-rule.py -- the dependency install in a fresh
worktree is never a question, in fix-freeform, fix-linear and fix-feedback, in
every discovered profile.

what it is written against

  an autopilot fix run stopped for an hour on "Run `pnpm install` in it?". the
  install is confined to the worktree, deleting the worktree undoes it, and
  lint, tests and type-check need it, so no answer except yes was useful.

  two later runs stopped to ask whether to run `mise trust` on the
  worktree's mise.toml, once with `make test` and `make check` blocked and
  once after the code was written. mise trusts a config by its path, so a
  worktree's byte-identical copy is untrusted, and the trust only adds an
  entry to the user's mise state.

why a separate checker

  fix-feedback is on check-transform.py's TRANSFORM_EXEMPT list, so its home
  and work copies are edited by hand and nothing compares them. nothing else
  compares the three skills with each other either.

the slices

  fix-freeform and fix-linear: in worktree.md, from the "Install dependencies
  without asking." paragraph to the end of the "Never judge an install by a
  piped command's exit code." paragraph. the end anchor is content this
  checker requires, so the bare-install rule is pinned too. a
  heading-to-heading slice would reach the isolation-guard entries that
  follow it in the same section.

  fix-feedback: Step 2's item 6 in SKILL.md, from its lead to the next
  unindented line.

  each start must match exactly once outside fences, and an unterminated slice
  is an error, never a fall back to end-of-file. the fence mask applies to
  the start and the stop search.

what each slice owes

  it says "without asking". fix-freeform and fix-linear also route a failure
  on a dead credential to the re-auth gate.

  it names `mise trust` and the "are not trusted" failure, so the worktree
  config is trusted before the install and again whenever a command fails
  on it.

  it carries no offer, no approval, no decline, no wait for the user, and no
  branch that installs only under `--autonomous`. matched case-insensitively
  over whitespace-normalised text.

in every .md file of the skill's folder, outside fences

  no "offer to install" anywhere in the skill, and in fix-feedback no row of
  the Autonomous Mode table names the install, because the install is no
  longer a gate that --autonomous relaxes.

the implementer briefs

  a subagent reads neither install passage, so its own brief has to carry
  the mise trust rule. fix-freeform and fix-linear: the implementer prompt's
  "- It reports a credential failure" bullet in plan.md, which also tells it
  to report a step that leaves the worktree, and the executor brief bullet
  "- The implementer keeps every `judgement` step." in build.md.
  fix-feedback: item "1. Make the code changes through the implementer
  agent." with its sub-bullets.
  each opener must match exactly once outside fences, the slice runs to the
  next unindented line, and it must name `mise trust`.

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


def only_start(problems, label, lines, mask, start_re, what):
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what} opener(s) matching '
                        f'{start_re.pattern!r}; expected 1')
        return None
    return starts[0]


def brief_slice(problems, label, lines, mask, start_re):
    start = only_start(problems, label, lines, mask, start_re, 'implementer brief')
    if start is None:
        return None
    stop = first_after(lines, mask, start + 1, NEXT_TOP_LEVEL)
    if stop is None:
        problems.append(f'{label}: the implementer brief at {start_re.pattern!r} '
                        f'runs to the end of the file')
        return None
    return ' '.join(lines[start:stop])


def install_slice(problems, label, lines, mask, start_re, prose_skill):
    start = only_start(problems, label, lines, mask, start_re, 'install passage')
    if start is None:
        return None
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


def read_lines(problems, folder, name, label):
    path = os.path.join(folder, name)
    if not os.path.isfile(path):
        problems.append(f'{label}: no {name} at {path}, but it is listed')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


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
    briefs = 0
    for profile in profiles:
        for skill, install_file, start_re, prose_skill in SKILLS:
            folder = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
            for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                if not name.endswith('.md'):
                    continue
                label = f'{profile}/{skill}/{name}'
                lines = read_lines(problems, folder, name, label) or []
                mask = fenced_mask(lines)
                for i, line in enumerate(lines):
                    if mask[i]:
                        continue
                    if OLD_OFFER.search(line):
                        problems.append(f'{label}: line {i + 1} still offers to install')
                    if skill == 'fix-feedback' and TABLE_ROW.match(line):
                        problems.append(f'{label}: line {i + 1} lists the install as a gate '
                                        f'that --autonomous relaxes; it is never a question')

            for name, brief_re in BRIEFS[skill]:
                label = f'{profile}/{skill}/{name}'
                lines = read_lines(problems, folder, name, label)
                if lines is None:
                    continue
                brief = brief_slice(problems, label, lines, fenced_mask(lines), brief_re)
                if brief is None:
                    continue
                briefs += 1
                if not MISE_TRUST.search(brief):
                    problems.append(f'{label}: the implementer brief at {brief_re.pattern!r} '
                                    f'does not carry the mise trust rule, so a subagent '
                                    f'stops to ask before it trusts the worktree config')

            label = f'{profile}/{skill}/{install_file}'
            lines = read_lines(problems, folder, install_file, label)
            if lines is None:
                continue
            text = install_slice(problems, label, lines, fenced_mask(lines), start_re, prose_skill)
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
            if not (MISE_TRUST.search(text) and NOT_TRUSTED.search(text)):
                problems.append(f'{label}: the install passage does not run `mise trust` '
                                f'on the worktree config and again on an "are not trusted" '
                                f'failure')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} install passage(s) and {briefs} implementer brief(s) across '
          f'{len(profiles)} discovered profile(s): {", ".join(profiles)}, '
          f'{len(SKILLS)} skill(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
