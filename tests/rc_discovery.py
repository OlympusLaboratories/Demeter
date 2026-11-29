#!/usr/bin/env python3
"""Resolve the profile rc copies, and locate a named region inside one."""

import collections
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import profile_discovery

MARKER = 'alias freshen='

HELPER_SPAN = ('_wt_in_repo() {', "alias wtc='wtclean'")

SHELLS = ('bash', 'zsh')

Copy = collections.namedtuple('Copy', 'where lines number text')

RULES = """rc_discovery.py - the one owner of "which files are rc copies" and
"where in one is a region".

  rc_copies(problems) returns (copies, searched): a Copy for every file
  directly under a profiles/<profile>/ directory that defines `alias freshen=`,
  and how many profile directories were searched to find them.

  a Copy carries `where` (profile/entry), `lines` (the whole file, split), and
  the `number` and `text` of the FIRST line starting with the marker.
  check-worktree-rcs.py reports that line and parses the alias out of it;
  check-wtclean-counts.py needs only the path and the lines. one record serves
  both rather than two walks answering the same question.

  profiles come from profile_discovery.names(), which is the one owner of that
  question - names() rather than discover() because these are dotfiles BESIDE
  .claude rather than inside it, so no capability directory discriminates them.
  a profile that ships no rc defining the marker simply contributes no copy.

  three guards, and each one is why a caller cannot just glob:

    .claude is skipped          it is the subject of check-transform.py and
                                holds no rc
    a symlink is skipped        the pi profile reaches the home profile's files
                                that way, so following one would count another
                                profile's copy twice
    a non-file is skipped       a directory named like an rc is not one
    an undecodable file is      a binary dotfile under a profile is not an rc,
    skipped                     and reading one must not abort the walk

  FEWER THAN TWO COPIES IS THE CALLER'S ERROR TO RAISE, not this file's to
  swallow. both callers treat it as the state in which every assertion they
  make would pass vacuously, and each says so in its own words - but the
  threshold belongs to what a checker asserts, so it is not decided here.

  span(lines, opener, closer) returns (text, problem): the slice from the first
  line starting `opener` through the first line after it starting `closer`, or
  (None, <why>) naming which anchor failed. closer=None is a one-line region -
  the opener's own line - which is why `alias update=` needs no special case at
  a call site.

  resolve_shells(problems, consequence) returns the shells from SHELLS that
  are on PATH, and appends one problem per shell that is not - splicing the
  caller's `consequence` into one shared wording. BOTH CALLERS ASSERT UNDER
  BOTH SHELLS AND THEY ASSERT DIFFERENT THINGS: check-worktree-rcs.py parses
  every region, check-wtclean-counts.py sweeps every planted state. so the
  consequence clause is the caller's and the rest is not, which is span()'s
  rule one function over - one wording for the shared half, the caller says
  what it is about.

  A MISSING SHELL IS A PROBLEM AND NOT A SKIP, and the shell that is present
  still runs. `command -v zsh || continue` exits 0 having asserted nothing,
  which reports success for a shell nothing reached - and collapsing to
  nothing when one is missing loses the coverage that was available. so the
  caller gets the present list and a problem for each absent one, and decides
  for itself what that costs.

  `rc_discovery.py shells` prints that same list, one shell per line, for
  the one consumer that cannot import it: check-publish-artifact.sh is shell,
  so it reads the roster the way it already reads the profile list. the
  subcommand is the LIST and nothing else - resolve_shells() stays python-side
  because the PATH check carries a wording each caller splices its own
  consequence into, and the shell checker writes its own failure text for that
  same reason.

  AN ANCHOR IS A RAW PREFIX, matched against the unstripped line. that is two
  decisions. a prefix rather than a whole line, because an anchor has to locate
  a region by name while leaving the region's content free to change - the WT
  defaults are written `: "${WT_ROOT:=.claude/worktrees}"`, so matching the
  whole line would pin the value and forbid exactly the edits a checker must
  allow. and raw rather than stripped, because that is what keeps go()'s closer
  meaning a COLUMN-0 `}`: its nested braces and inline `{ ... }` cannot close
  the region early.

  ONE WORDING PER ANCHOR FAILURE. the caller prepends its own `where` and the
  region's label and adds nothing else, so an anchor that moved is reported as
  an anchor that moved, by every caller, rather than as whatever each one
  happened to notice downstream.

what it is written against:

  check-wtclean-counts.py and check-worktree-rcs.py each located the helper
  span on their own. three things were written down twice: the two span
  anchors, the rc-copy discovery loop with its guards, and the anchor scan
  itself, down to both of its failure messages.

  that is the roster defect this repo keeps rediscovering, one level over from
  where it was last fixed - the answer to WHERE IS THE SPAN lived in two places
  a human had to remember to edit together. change an anchor and one checker
  finds the span while the other reports it absent, which is at least loud.

  the worse case was the quiet one, because THE TWO FILES FAILED DIFFERENTLY ON
  THE SAME INPUT. check-worktree-rcs.py appended the copy before trying its
  regions, so an unlocatable region was a hard anchor failure. In
  check-wtclean-counts.py a copy only counted once its span extracted, so the
  same anchor change emptied the list and tripped the fewer-than-two guard
  instead: one cause, reported as `every assertion would pass vacuously`, which
  is a sentence about coverage rather than about an anchor. that is why
  rc_copies() counts COPIES and span() is a separate call - the vacuous guard
  now answers `are there rc copies`, and the anchor answers for itself.

why the anchors for the shared region live here, and the shell list with them

  HELPER_SPAN is the one pair both callers need, and the only pair that was
  duplicated. SHELLS arrived the same way: it lived in check-worktree-rcs.py
  alone until check-wtclean-counts.py started driving the span under zsh as
  well as bash, and a second copy of a two-element tuple is where the
  hand-maintained roster begins. it belongs here because the fact is about the
  COPY SET rather than about either checker - one of the discovered copies is
  a .bashrc and the rest are zsh, so every region has to work under both, and
  this file is what answers which copies there are.

  deriving the list per copy from its filename was rejected: that would say
  which shell each copy is read by, and the property is that EVERY copy works
  under BOTH, because the set spans them. a derived per-copy list answers a
  question neither checker asks.

  SHELLS IS THE LIST FOR THE SUITE, which it was not at first. it began as
  the list for this file's two python callers, while check-publish-artifact.sh
  wrote the roster down a second time and carried the same
  missing-shell-is-not-a-skip rule, down to a shared closing clause - being
  shell and unable to import this. nothing compared the two, so adding a
  shell, dropping one, or changing how an absent one is reported moved in both
  places with the suite green either way.

  what closed it was already in that file, for the neighbouring fact: it
  reaches profile_discovery.py by SHELLING OUT to it -
  `profile_discovery.py discover scripts` - precisely so it carries no copy of
  those guards, and it had simply not taken that route for the shell list. so
  the fix is a subcommand here and the same read there, rather than two copies
  held in step by a comment, which is one copy and a comment.

  ONLY THE LIST IS SHARED, AND THE CONSEQUENCE CLAUSE IS STILL THE CALLER'S.
  that is the distinction one function down, reaching the third caller
  unchanged: the python callers splice theirs into resolve_shells()'s wording,
  and the shell checker writes its own, naming the fused --folder argument its
  arm exists to catch. a shared list is one fact with one owner; a shared
  sentence would be three checkers claiming to assert the same thing.

  check-worktree-rcs.py's REGIONS stays the owner of WHICH regions exist and
  what rule each carries - another is still one more entry there - and its
  entry for this region references the pair rather than restating it.

  the rejected alternative was for check-wtclean-counts.py to importlib-load
  check-worktree-rcs.py and read REGIONS. no checker under tests/ imports a
  sibling checker; importlib there only ever loads the SUBJECT under test. and
  it works against the fix: one defect in check-worktree-rcs.py would then
  report as two red checkers, which is the two-diagnoses-for-one-cause shape
  this file exists to remove.

why it reads profile_discovery.REPO rather than keeping its own

  the profiles directory is resolved at CALL time from profile_discovery.REPO,
  so there is one knob and this file cannot disagree with names() about which
  tree it is looking at. both callers used to compute their own PROFILES from
  their own REPO while taking the name list from profile_discovery - harmless
  only because the two constants agreed, and a planted tree is exactly where
  they would not.

  names is reached as profile_discovery.names() rather than imported by name,
  for the same reason: `from ... import names` binds a second reference that a
  planted tree would have to repoint separately, which is one knob presented as
  one and behaving as two.

why it is declared in run-all.sh HELPERS

  run-all.sh runs every tests/*.py as a checker. a module defining only
  functions would run, exit 0 and be counted as a checker asserting nothing -
  the one hole that file documents about itself and says nothing can infer. so
  a bare invocation of this file prints what it discovers and exits 1, naming
  itself a helper: forgetting the declaration is loud rather than silent.
  `rules`, `list` and `shells` are the read-only forms and exit 0.

  check-rc-discovery.py is what pins the behaviour above, on
  check-profile-discovery.py's precedent and for its reason: two checkers trust
  this file from the day it lands, and nothing would assert what it returns, so
  deleting a guard would leave both of them green while the set they cover
  silently changed. it drives these functions against planted trees rather than
  reimplementing the guards, because a test that copies the logic cannot catch
  the logic being deleted.
"""


def rc_copies(problems):
    found = []
    searched = 0
    root = os.path.join(profile_discovery.REPO, 'profiles')
    for profile in profile_discovery.names():
        directory = os.path.join(root, profile)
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
            for number, text in enumerate(lines, 1):
                if text.startswith(MARKER):
                    found.append(
                        Copy(f'{profile}/{entry}', lines, number, text))
                    break
    return found, searched


def resolve_shells(problems, consequence):
    present = [shell for shell in SHELLS if shutil.which(shell)]
    for shell in SHELLS:
        if shell in present:
            continue
        problems.append(
            f'{shell} is not on PATH, so {consequence}. one of these copies '
            f'is a .bashrc and the rest are zsh, so a shell this checker '
            f'cannot reach is coverage it cannot claim - and a skip that '
            f'still exits 0 reads as a pass')
    return present


def span(lines, opener, closer):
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
        return None, (
            f'has no line starting {opener!r}, so it cannot be located. every '
            f'copy carries this region, and an absent one is a failure rather '
            f'than a silent skip')
    if closed is None:
        return None, (
            f'opens at line {opened + 1} and never closes - no line starting '
            f'{closer!r} after it. an unterminated region would silently run '
            f'to end of file and assert over the wrong text')
    return '\n'.join(lines[opened:closed + 1]), None


def report():
    problems = []
    present = resolve_shells(problems, 'nothing below would be driven under it')
    found, searched = rc_copies(problems)
    print('  %-10s %s' % ('shells', ', '.join(present) if present else '(none)'))
    print('  %-10s %d profile(s)' % ('searched', searched))
    print('  %-10s %d: %s' % ('copies', len(found),
                              ', '.join(copy.where for copy in found)
                              if found else '(none)'))
    for copy in found:
        text, problem = span(copy.lines, *HELPER_SPAN)
        shape = ('%d line(s)' % len(text.splitlines())) if text else problem
        print('  %-10s %s: %s' % ('span', copy.where, shape))
    for problem in problems:
        print('  %-10s %s' % ('problem', problem))


def main(argv):
    if len(argv) > 1 and argv[1] == 'rules':
        print(RULES, end='')
        return 0
    if len(argv) > 1 and argv[1] == 'shells':
        print('\n'.join(SHELLS))
        return 0
    if len(argv) > 1 and argv[1] == 'list':
        report()
        return 0
    print('rc_discovery.py is a helper, not a checker. it discovers:')
    report()
    print()
    print('declare it in run-all.sh HELPERS, or call it as '
          '`rc_discovery.py list`.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
