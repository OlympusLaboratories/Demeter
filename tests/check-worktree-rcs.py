#!/usr/bin/env python3
"""Pin the worktree regions in every profile rc: identical, sweep ungated, catch-up gated."""

import os
import re
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = os.path.join(REPO, 'profiles')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import names

DEFINITION = re.compile(r"^alias freshen=(?P<quote>['\"])(?P<body>.*)(?P=quote)\s*$")

OVERRIDABLE = re.compile(r'^: "\$\{WT_[A-Z_]+:=[^}]*\}"\s*$')
DECLARATION = re.compile(r'^\s*local\s+(?P<names>.*)$', re.M)
SHADOWED = re.compile(r'(^|\s)path(=|\s|$)')

NON_PORTABLE = (
    ('${(', 'a zsh parameter-expansion flag'),
    ('setopt', 'a zsh builtin'),
    ('zmodload', 'a zsh builtin'),
    ('zstyle', 'a zsh builtin'),
    ('autoload', 'a zsh builtin'),
    ('shopt', 'a bash builtin'),
    ('local -n', 'a bash nameref zsh rejects'),
)

SHELLS = ('bash', 'zsh')


def fetches_before_pulling(text):
    fetch = text.find('git fetch')
    pull = text.find('git pull')
    if fetch < 0:
        return ['names no `git fetch`, so the refs wtclean reads are whatever '
                'the last run left behind']
    if 0 <= pull < fetch:
        return ['pulls before it fetches. the fetch has to complete first, '
                'because a refused `git pull --rebase` still has to leave the '
                'refs current - that ordering is what makes freshen\'s ungated '
                'sweep correct rather than merely reached']
    return []


def stays_overridable(text):
    problems = []
    for line in text.split('\n'):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if OVERRIDABLE.match(line):
            continue
        problems.append(
            f'carries {stripped!r}, which is not a `: "${{NAME:=value}}"` '
            f'default. a bare assignment overwrites a value the environment '
            f'already set, so wt and wtclean stop being overridable')
    return problems


def resolve_shells(problems):
    present = [shell for shell in SHELLS if shutil.which(shell)]
    for shell in SHELLS:
        if shell in present:
            continue
        problems.append(
            f'{shell} is not on PATH, so no region below was parsed under it. '
            f'one of these copies is a .bashrc and the rest are zsh, so a '
            f'shell this checker cannot reach is coverage it cannot claim - '
            f'and a skip that still exits 0 reads as a pass')
    return present


def parses_under_every_shell(text, shells):
    problems = []
    for shell in shells:
        done = subprocess.run((shell, '-n'), input=f'{text}\n',
                              capture_output=True, text=True)
        complained = done.stderr.strip()
        if not done.returncode and not complained:
            continue
        said = complained.splitlines()[0] if complained else (
            f'exited {done.returncode} silently')
        problems.append(
            f'does not parse under {shell}: {said}. one of these copies is a '
            f'.bashrc and the rest are zsh, so every region has to parse '
            f'under both - and no denylist of constructs can answer this for '
            f'a construct nobody has met yet')
    return problems


def portable_across_bash_and_zsh(text):
    problems = []
    for needle, what in NON_PORTABLE:
        if needle in text:
            problems.append(
                f'uses {needle!r}, {what}. one of these copies is a .bashrc '
                f'and the rest are zsh, so the block has to run under both')
    for names in DECLARATION.findall(text):
        if SHADOWED.search(names):
            problems.append(
                f'declares a local named `path` ({names!r}), which shadows '
                f'$PATH under zsh. that is why the existing local is `wp`')
    return problems


REGIONS = (
    ('the helper span', '_wt_in_repo() {', "alias wtc='wtclean'",
     (portable_across_bash_and_zsh,)),
    ('the `alias update=` line', 'alias update=', None,
     (fetches_before_pulling,)),
    ('the WT_ROOT/WT_STALE_DAYS defaults', ': "${WT_ROOT:=',
     ': "${WT_STALE_DAYS:=', (stays_overridable,)),
    ('the `go()` function', 'go() {', '}',
     (portable_across_bash_and_zsh,)),
)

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
    four named regions are byte-identical   each located by its own anchors,
                                            and each reported under its own
                                            name so a divergence says where
    each region keeps its own property      the rule below. identity catches a
                                            change to one copy; only a named
                                            rule catches the same regression
                                            applied to all of them
    every region parses under both shells   `bash -n` and `zsh -n` over the
                                            extracted text, for every region of
                                            every copy, fed on stdin. a shell
                                            that prints to stderr fails whatever
                                            it exited, and a shell that is not
                                            on PATH is a failure rather than a
                                            skip

  the regions, in the order they are reported, and the rule each one carries:

    the helper span                 `_wt_in_repo() {` through
                                    `alias wtc='wtclean'`, the block holding
                                    wt, wtl and wtclean.
                                    rule: portable across bash and zsh
    the `alias update=` line        one line. the pull chain freshen calls,
                                    and the stage whose refusal was the defect
                                    this checker was first written against.
                                    rule: it fetches before it pulls
    the WT defaults                 `: "${WT_ROOT:=` through
                                    `: "${WT_STALE_DAYS:=` - where wt creates
                                    worktrees, and when wtclean calls one
                                    stale.
                                    rule: both stay `: "${NAME:=value}"`
                                    defaults the environment can override
    the `go()` function             `go() {` through a column-0 `}` - the
                                    checkout that treats worktrees as
                                    branches.
                                    rule: portable across bash and zsh

  the parse check is not in that table, because it is carried by every region
  rather than declared per region. a list of which regions get it is one more
  thing a fifth region can be left off, which is the defect three sections of
  this file are already about.

  it reports how many profiles were searched, how many copies it found, each
  region's size, and the shells every extracted region was parsed under. fewer
  than two copies is an error - the state in which every assertion above would
  pass vacuously. so is a region that cannot be located, or one that opens and
  never closes, because an assertion scoped to a slice is only as strong as the
  slice.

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

why four named regions and not one wide span

  the block was pinned in two pieces, so three regions sat outside it,
  identical in every copy and compared by nothing: the pull chain the alias
  calls, the two WT defaults, and go(). an edit landing in three of four copies
  passed every check in the repo, and so did one applied identically to all
  four - the case check-transform.py structurally cannot see.

  extending the one span to cover them all would be cheaper and is wrong twice.
  it reports `3 different helper spans` and says nothing about which region
  drifted. and it fails on a correct repo the moment a profile legitimately
  inserts a machine-specific line between them - the regions are contiguous
  today, while the text around them is per-machine by design: two of the rcs
  carry 136 differing lines, every one of them outside these four regions. so
  the regions are named, and a fifth is one more entry in REGIONS rather than
  one more hand-written extraction.

why identity alone was not enough

  byte-identity across copies structurally cannot see a change applied
  identically to all of them - the copies are still identical to each other.
  measured: drift planted in one copy of each region is caught, and the same
  edit applied to all four exits 0. the helper span had that hole from the day
  it was pinned.

  what catches a uniform regression is a named rule, which is what the freshen
  separators already were - that is why reverting all four to `&&` was
  distinguished while an identical cosmetic edit passed. so each region carries
  one property that must stay true, drawn from a reason already written down in
  this repo rather than invented here:

    update fetches before it pulls   its `git fetch --prune` completes before
                                     the pull refuses, so the refs wtclean
                                     reads are current on exactly the run that
                                     failed. that ordering is what makes the
                                     ungated sweep correct rather than merely
                                     reached
    the WT defaults stay defaults    `: "${NAME:=value}"` yields to a value the
                                     environment already set; a bare
                                     assignment overwrites it
    the block runs under both shells one of the four copies is a .bashrc and
                                     the rest are zsh. shell/AGENTS.md recorded
                                     that rule for the span and nothing
                                     enforced it anywhere, go() included

  a value is not a property. changing WT_ROOT or WT_STALE_DAYS identically in
  every copy passes, because that is a configuration edit rather than drift -
  the checker has to guard these regions without forbidding edits to them.

  NON_PORTABLE was measured under both shells rather than recalled, every entry
  run as a snippet: `${(`, setopt, autoload, zmodload and zstyle are rejected by
  bash, and shopt and `local -n` are rejected by zsh. `declare` was dropped from
  a first draft of that list because both shells accept it - a portability rule
  that forbids a portable construct is not a stricter safety rule, it is a
  wrong one, and it would forbid a legitimate edit while claiming to prevent a
  breakage that cannot happen.

why the denylist is kept beside a parse check that supersedes nothing

  a denylist catches only what somebody thought to write down, and for a long
  time it was the only thing enforcing this rule - so a construct nobody had
  met yet passed and broke the .bashrc, or the three zsh copies, with nothing
  reporting it. that is what the parse check answers: `bash -n` and `zsh -n`
  name a construct the shell cannot parse without anybody having listed it.

  the obvious next move is to delete NON_PORTABLE, and the measurement says
  not to. every one of its seven entries was parsed as a snippet under both
  shells, and all seven exit 0 under `bash -n` and `zsh -n` alike - the five
  zsh-only ones because bash parses `setopt nullglob` perfectly well as a
  command it does not have, the two bash-only ones for the mirror reason. run
  rather than parsed, the same seven split exactly as the paragraph above says.

  so the overlap between the two mechanisms is zero. the denylist is the
  runtime half and the parse check is the syntax half, and neither can see the
  other's set. deleting either one loses coverage outright rather than
  deduplicating it.

why the parse check reads stderr and not only the exit status

  `zsh -n` reports a parse error inside a function body on stderr and then
  exits 0. measured by planting `coproc mine { cat; }` into the real span and
  parsing that exact text: stderr says `zsh: parse error near '}'` and the
  status is 0, because the status reflects the last construct parsed rather
  than whether anything failed - the same input at top level exits 1. a first
  draft of this check keyed on the status alone and let both of the mutations
  it exists for straight through.

  so a shell that prints to stderr is a failure whatever it exited, and the
  first line of what it printed goes in the message. the risk is the other
  way - a shell that chatters on legitimate input would be a false positive -
  and that is the direction to accept, because a false positive here is loud
  on its first run and names the text it objected to, while a false negative
  is the silence this whole checker is about. both shells print nothing on all
  four regions of all four copies today.

what the parse check cannot see, which is narrower than `a runtime difference`

  inside a function body the two shells catch grammar errors and not
  parameter-expansion errors. measured, planted into the real span: `coproc`
  and a `;;&` case arm are bash-only grammar and zsh rejects both; `${v^^}`
  and `${!v}` are bash-only expansions and zsh accepts them inside a function
  while rejecting them at top level, because the expansion is not evaluated
  until the function runs.

  that matters more than it sounds, because the span is almost entirely
  function bodies - `_wt_in_repo`, `wt`, `wtl`, `wtclean` and `go` - so the
  class the check misses is the class most of this code is written in. the
  denylist covers the entries it names and nothing wider, so a bash-only
  expansion nobody has listed is still uncovered. that is a real remaining
  hole, stated here rather than implied, and closing it needs the behavioural
  option: driving the span under zsh the way check-wtclean-counts.py drives it
  under bash.

why a missing shell is a failure and not a skip

  `zsh` is not guaranteed on a linux CI runner, and the tempting shape is
  `command -v zsh || continue`, which exits 0 having asserted nothing. the run
  then reports success for a shell it never reached - the asserting-a-negative
  -from-an-absence defect this repo keeps rediscovering, and the reason
  shell-checks.yml now makes sure zsh is installed before it calls the suite.
  a shell that is present still runs when its sibling is missing, so the report
  names what was covered rather than collapsing to nothing.

why the regions are fed on stdin

  both shells accept `-n` with the script on stdin, so no temporary file is
  written and no path appears in the failure message. the message carries the
  shell's own first stderr line instead, which is the part that says where.

why an anchor is a raw prefix

  it has to locate a region by name while leaving the region's content free to
  change. an exact-match anchor cannot: the WT defaults are written
  `: "${WT_ROOT:=.claude/worktrees}"`, so matching the whole line would pin the
  value and forbid the edits this checker must allow. matching the raw line
  rather than the stripped one is what keeps go()'s closer meaning a column-0
  `}`, so its nested braces and inline `{ ... }` cannot close the region early.

  a one-line region declares no closer at all, which is why `alias update=`
  needs no special case at the call site.

why the profile list is derived

  profile_discovery.names() owns it, so a profile added under profiles/ is
  searched without anyone remembering to edit this file -
  check-profile-literals.py refuses a roster written down here. names() rather
  than discover() is deliberate: these are dotfiles beside .claude rather than
  inside it, so no capability directory discriminates them, and a profile that
  ships no rc defining the alias simply contributes no copy.
"""


def region_of(lines, where, region, problems):
    label, opener, closer, _rules = region
    opened = closed = None
    for number, text in enumerate(lines):
        if opened is None:
            if text.startswith(opener):
                opened = number
                if closer is None:
                    closed = number
                    break
        elif text.startswith(closer):
            closed = number
            break
    if opened is None:
        problems.append(
            f'{where}: defines `alias freshen=` but has no line starting '
            f'{opener!r}, so {label} cannot be located. every copy carries '
            f'this region, and an absent one is a failure rather than a '
            f'silent skip')
        return None
    if closed is None:
        problems.append(
            f'{where}:{opened + 1}: {label} opens and never closes - no line '
            f'starting {closer!r} after it. an unterminated region would '
            f'silently run to end of file and assert over the wrong text')
        return None
    return '\n'.join(lines[opened:closed + 1])


def discover(problems, shells):
    found = []
    regions = {region[0]: {} for region in REGIONS}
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
                    for region in REGIONS:
                        extracted = region_of(lines, where, region, problems)
                        if extracted is None:
                            continue
                        regions[region[0]][where] = extracted
                        rules = (parses_under_every_shell(extracted, shells),)
                        rules += tuple(rule(extracted) for rule in region[3])
                        for complaints in rules:
                            for complaint in complaints:
                                problems.append(
                                    f'{where}: {region[0]} {complaint}')
                    break
    return found, regions, searched


def separator_before(body, stage):
    index = body.find(stage)
    if index < 0:
        return None
    return body[:index].rstrip()[-2:]


def report_divergence(problems, label, items):
    distinct = set(items.values())
    if len(distinct) < 2:
        return
    problems.append(
        f'{len(distinct)} different {label} across {len(items)} copy(ies); '
        f'every copy must be byte-identical and nothing else in this repo '
        f'compares them:')
    for value in sorted(distinct):
        holders = sorted(where for where, text in items.items() if text == value)
        shown = value if '\n' not in value else f'{len(value.splitlines())} lines'
        problems.append(f'    in {", ".join(holders)}: {shown}')


def main():
    if len(sys.argv) > 1:
        if sys.argv[1] == 'rules':
            print(RULES, end='')
            return 0
        print(f'usage: tests/{os.path.basename(__file__)} [rules]')
        return 2

    problems = []
    shells = resolve_shells(problems)
    found, regions, searched = discover(problems, shells)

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
        {where: text for where, _line, text in found})
    for region in REGIONS:
        report_divergence(
            problems, f'copy(ies) of {region[0]}', regions[region[0]])

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    sizes = ', '.join(
        f'{region[0]} at '
        f'{len(next(iter(regions[region[0]].values())).splitlines())} line(s)'
        for region in REGIONS if regions[region[0]])
    located = sum(len(regions[region[0]]) for region in REGIONS)
    print(f'ok: {len(found)} identical copy(ies) of `alias freshen=` across '
          f'{searched} profile(s), each reaching wtclean and git status '
          f'whatever the pull did and each falling back to a gated '
          f'`{CATCH_UP}`, over {len(REGIONS)} identical region(s) - '
          f'{sizes} - and {located} extracted region(s) each parsed under '
          f'{" and ".join(shells)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
