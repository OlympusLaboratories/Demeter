#!/usr/bin/env python3
"""Pin the worktree block in every profile rc: identical, sweep ungated, catch-up gated."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = os.path.join(REPO, 'profiles')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import names

DEFINITION = re.compile(r"^alias freshen=(?P<quote>['\"])(?P<body>.*)(?P=quote)\s*$")
SPAN_OPEN = '_wt_in_repo() {'
SPAN_CLOSE = "alias wtc='wtclean'"

STAGES = (
    ('update', 'the pull'),
    ('git rebase', 'the default-branch rebase'),
    ('wtclean', 'the worktree sweep'),
    ('git status', 'the closing status'),
)

CATCH_UP = 'merge --ff-only'
GATE_TOKENS = (
    ('rev-parse', 'where HEAD actually stands'),
    ('DEFAULT_BRANCH', 'the branch it has to equal'),
)

RULES = """check-worktree-rcs.py - one worktree block, sweep ungated, catch-up gated.

what it checks:

  every file directly under a profiles/<profile>/ directory that defines
  `alias freshen=`, discovered rather than listed. for each one:

    the alias names all four stages         update, git rebase, wtclean and
                                            git status. the sweep must be
                                            reached, not deleted
    the pull chain stays gated              `&&` before git rebase, so a failed
                                            fetch does not rebase onto a stale
                                            ref
    the sweep is not gated                  `;` and never `&&` before wtclean
    the status is not gated                 `;` and never `&&` before git
                                            status, so the dirty file is
                                            reported even when the pull refused
    the catch-up has a failure branch       a `||`, and after `git rebase`, so
                                            it is the failure branch of the
                                            whole pull chain
    that branch does the catch-up           it names `merge --ff-only`, the one
                                            command that advances the default
                                            branch over a dirty tree
    and the catch-up is gated               that branch also names `rev-parse`
                                            and `DEFAULT_BRANCH`, so it fires
                                            only where a fast-forward is the
                                            operation asked for
    the alias is byte-identical everywhere  nothing else in the repo compares
                                            the copies
    the helper span is byte-identical        from `_wt_in_repo() {` through
                                            `alias wtc='wtclean'`, the block
                                            holding wt, wtl, wtclean and go

  it reports how many profiles were searched and how many copies it found.
  fewer than two copies is an error - the state in which every assertion above
  would pass vacuously. so is a span that opens and never closes, because an
  assertion scoped to a slice is only as strong as the slice.

what it is written against:

  freshen joined every stage with `&&`, and update ends in
  `git pull <branch> --rebase`, which refuses on any unstaged tracked change.
  so the `&&` short-circuited and wtclean never ran. that is not an edge case
  on this machine: vscode/settings.json is symlinked into the repo and the
  editor writes UI changes back to it as a tracked diff, which CLAUDE.md
  documents as deliberate. observed twice, on the OLY-264 and OLY-262 runs,
  both times with autopilot Step 10d leaving the merged worktree and branch
  behind for a hand-run fallback.

  measured in a throwaway repo rather than reasoned about: the old shape exits
  128 with the worktree and its branch both surviving and no status printed,
  and the decoupled shape reports `1 worktree(s) removed` with the user's dirty
  file untouched.

  decoupling fixed the sweep and left the pull, so the default branch still did
  not move on a dirty checkout - and on this box the pull is the deploy, since
  ~/.claude/skills/<name> are symlinks into the clone and a merged skill change
  is live only once the working tree holds it. the `||` branch is the fix, and
  the gate is why it is three assertions rather than one: freshen is documented
  as runnable from inside a worktree, where update rebases the current feature
  branch and a fast-forward to the default branch is not a fast-forward at all.
  ungated, the fallback prints `Not possible to fast-forward` on every dirty
  worktree run - a gate that fires on correct behaviour is a gate people
  switch off. gating on the branch rather than on standing in the main checkout
  also declines the two cases a toplevel comparison gets wrong: the main
  checkout sitting on a feature branch, and a conflicted rebase, which detaches
  HEAD and would otherwise be handed a merge mid-rebase.

why a checker is owed

  four files define this alias, not the two the ticket's scope named: two
  profiles carry it in .zshrc, and a third carries it in both .zshrc.local and
  .bashrc. check-transform.py cannot see any of them - it walks only
  profiles/<profile>/.claude, so the four copies are compared by nothing. an
  edit landing in three of four would have passed every check in the repo,
  which is the same shape as a clause deleted from one skill and not its
  sibling.

  shell/AGENTS.md already named that hazard and prescribed `md5` over the
  helper span as the check - by hand. a manual step is the same roster defect
  in a different costume, since it runs only when somebody remembers, so the
  span is asserted here too and that paragraph now points at this file.

why the separators are asserted and not the whole alias

  pinning the line verbatim would forbid every later edit to freshen, which is
  how a defence ends up forbidding the feature instead of the attack. what the
  ticket is about is the separator before the sweep, so that is what is pinned
  by name, with byte-identity across copies carrying the rest.

  the catch-up assertions follow that rule and stop where it stops. the gate is
  asserted as `rev-parse` and `DEFAULT_BRANCH` appearing in the `||` branch,
  never as a spelling of the test, so `[ ... ]` may become `test`, or
  `--abbrev-ref HEAD` may become `--symbolic-full-name`, without this file
  objecting. what that cannot catch is a gate written backwards, which no text
  assertion can tell from a correct one. a driven harness would, and it is
  deliberately not built: it means standing up a throwaway git repository on
  every suite run, and an inverted gate is loud on the first invocation where
  an identical deletion across all four copies is silent forever. byte-identity
  is what covers an edit landing in three of four; these three cover all four
  losing the fallback together.

why the profile list is derived

  profile_discovery.names() owns it, so a profile added under profiles/ is
  searched without anyone remembering to edit this file -
  check-profile-literals.py refuses a roster written down here. names() rather
  than discover() is deliberate: these are dotfiles beside .claude rather than
  inside it, so no capability directory discriminates them, and a profile that
  ships no rc defining the alias simply contributes no copy.
"""


def span_of(lines, where, problems):
    opened = closed = None
    for number, text in enumerate(lines):
        if opened is None and text.strip() == SPAN_OPEN:
            opened = number
        elif opened is not None and text.strip() == SPAN_CLOSE:
            closed = number
            break
    if opened is None:
        problems.append(
            f'{where}: defines `alias freshen=` but has no {SPAN_OPEN!r}; the '
            f'alias calls wtclean, so the helper block has to be here')
        return None
    if closed is None:
        problems.append(
            f'{where}:{opened + 1}: the helper span opens and never closes - '
            f'no {SPAN_CLOSE!r} after it. an unterminated span would silently '
            f'run to end of file and assert over the wrong text')
        return None
    return '\n'.join(lines[opened:closed + 1])


def discover(problems):
    found = []
    spans = {}
    searched = 0
    for profile in names():
        directory = os.path.join(PROFILES, profile)
        if not os.path.isdir(directory):
            problems.append(
                f'{profile}: listed under profiles/ but no such directory')
            continue
        searched += 1
        for entry in sorted(os.listdir(directory)):
            path = os.path.join(directory, entry)
            if entry == '.claude' or os.path.islink(path) or not os.path.isfile(path):
                continue
            try:
                with open(path, encoding='utf-8') as handle:
                    lines = handle.read().split('\n')
            except (UnicodeDecodeError, OSError):
                continue
            where = f'{profile}/{entry}'
            for number, text in enumerate(lines, 1):
                if text.startswith('alias freshen='):
                    found.append((where, number, text))
                    span = span_of(lines, where, problems)
                    if span is not None:
                        spans[where] = span
                    break
    return found, spans, searched


def separator_before(body, stage):
    index = body.find(stage)
    if index < 0:
        return None
    return body[:index].rstrip()[-2:]


def report_divergence(problems, label, items, detail):
    distinct = set(items.values())
    if len(distinct) < 2:
        return
    problems.append(
        f'{len(distinct)} different {label} across {len(items)} copy(ies); '
        f'every copy must be byte-identical and nothing else in this repo '
        f'compares them:')
    for value in sorted(distinct):
        holders = sorted(where for where, text in items.items() if text == value)
        problems.append(f'    in {", ".join(holders)}: {detail(value)}')


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == 'rules':
            print(RULES, end='')
            return 0
        print(f'usage: tests/{os.path.basename(__file__)} [rules]')
        return 2

    problems = []
    found, spans, searched = discover(problems)

    if len(found) < 2:
        print(f'{len(found)} copy(ies) of `alias freshen=` found across '
              f'{searched} profile(s) - want at least 2. every assertion in '
              f'this checker would pass vacuously, so this is a failure rather '
              f'than a clean run')
        return 1

    for where, line, text in found:
        match = DEFINITION.match(text)
        if not match:
            problems.append(
                f'{where}:{line}: cannot parse the alias definition ({text!r})')
            continue
        body = match.group('body')

        for stage, label in STAGES:
            if stage not in body:
                problems.append(
                    f'{where}:{line}: the alias no longer names {stage!r} '
                    f'({label}). decoupling the stages must not drop one')

        if 'git rebase' in body and separator_before(body, 'git rebase') != '&&':
            problems.append(
                f'{where}:{line}: the pull chain is no longer gated - want '
                f'`&&` before `git rebase`, so a failed fetch does not rebase '
                f'onto a stale ref')

        for stage in ('wtclean', 'git status'):
            if stage not in body:
                continue
            separator = separator_before(body, stage)
            if separator == '&&':
                problems.append(
                    f'{where}:{line}: `{stage}` is gated behind the pull with '
                    f'`&&`. a refused `git pull --rebase` short-circuits it, '
                    f'which is the defect this checker exists for - use `;`')
            elif separator is not None and not separator.endswith(';'):
                problems.append(
                    f'{where}:{line}: want `;` before `{stage}`, found '
                    f'{separator!r}')

        if '||' not in body:
            problems.append(
                f'{where}:{line}: the alias has no `||` branch, so a refused '
                f'pull leaves the default branch behind - the sweep runs and '
                f'the branch never moves, which is what the catch-up fallback '
                f'is for')
        else:
            fallback = body.split('||', 1)[1]
            if 'git rebase' in body and body.index('||') < body.index('git rebase'):
                problems.append(
                    f'{where}:{line}: the `||` comes before `git rebase`, so '
                    f'the fallback is not the failure branch of the whole pull '
                    f'chain and a refused rebase reaches nothing')
            if CATCH_UP not in fallback:
                problems.append(
                    f'{where}:{line}: the `||` branch does not name '
                    f'{CATCH_UP!r}. a rebase and a `pull --rebase` both refuse '
                    f'on an unstaged tracked change, so only a fast-forward '
                    f'merge advances the default branch over a dirty tree')
            for token, label in GATE_TOKENS:
                if token not in fallback:
                    problems.append(
                        f'{where}:{line}: the `||` branch does not name '
                        f'{token!r} ({label}), so the catch-up is ungated. run '
                        f'from a worktree on a feature branch it would attempt '
                        f'a fast-forward that is not one, and print `Not '
                        f'possible to fast-forward` on every dirty run')

    report_divergence(
        problems, '`alias freshen=` line(s)',
        {where: text for where, _line, text in found},
        lambda value: value)
    report_divergence(
        problems, 'helper span(s)', spans,
        lambda value: f'{len(value.splitlines())} lines')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    span_lines = len(next(iter(spans.values())).splitlines()) if spans else 0
    print(f'ok: {len(found)} identical copy(ies) of `alias freshen=` across '
          f'{searched} profile(s), each reaching wtclean and git status '
          f'whatever the pull did and each falling back to a gated '
          f'`{CATCH_UP}`, over an identical {span_lines}-line helper span')
    return 0


if __name__ == '__main__':
    sys.exit(main())
