#!/usr/bin/env python3

import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUDE_MD = os.path.join(REPO, "CLAUDE.md")
RUN_ALL = os.path.join(REPO, "tests", "run-all.sh")

FENCE = "```"
STRUCTURE_HEAD = "Demeter/"
SLICE_OPENER = "  tests/"
SIBLING = re.compile(r"^ {2}\S")
ENTRY = re.compile(r"^ {4}([A-Za-z0-9_.-]+\.(?:py|sh))(?:\s|$)")

RULES = """
tests/check-claude-md-roster.py - CLAUDE.md's tests/ roster, asserted in both
directions and derived from run-all.sh rather than written down here.

the roster was another hand-maintained list of the kind this repo has already
fixed by deriving it - shell-checks.yml's per-checker steps, that workflow's
paths: filter, the three-name PROFILES constant in eleven checkers, and the
wtclean span anchors in two. it was already out of sync when this checker was
written: 33 discovered checkers against 32 roster entries, with five
checkers carrying no line at all. every path those five assert about still
existed, so they kept passing and simply went undocumented, with nothing saying
so. a checker missing from the roster reads as a checker that does not exist,
which is how the same assertion gets written twice - or, worse, how a gap is
assumed to be covered.

what is checked

  forward      every name tests/run-all.sh list emits has a roster entry.
               run-all.sh is the one owner of "which checkers are real", so a
               new checker is covered here with no edit to this file
  reverse      every roster entry names a file that exists under tests/
  uniqueness   no entry appears twice

  the reverse direction is EQUIVALENT to "discovery union HELPERS union
  run-all.sh", which is the set a naive roster-line-to-discovered-checker
  comparison gets wrong: four entries - check_link_roots.py,
  profile_discovery.py, rc_discovery.py and run-all.sh itself - are legitimately
  rostered and legitimately not discovered, three being declared HELPERS and the
  fourth the entry point. run-all.sh's own discover() is every tests/*.py and
  *.sh minus itself minus HELPERS, so that union is exactly "exists under
  tests/". the existence form is used because it needs no second parse of
  run-all.sh's internals and it is the property as stated.

how the slice is resolved, and why each end is bounded

  the fenced block whose first content line is Demeter/, then the single line
  opening with two spaces and tests/, terminated by the next line at indent 2.
  both ends are bounded on content this checker independently requires.

  an UNTERMINATED slice is an error, never a fall back to end-of-file. that is
  check-swarm-opt-in-rule.py's own recorded defect, where a terminator matching
  nothing silently widened a slice to the rest of the file. a missing fence, a
  missing or repeated tests/ opener, and zero discovered checkers are errors
  too; zero discovered is the one state in which every assertion here would pass
  vacuously.

two extraction traps, both measured against the real file

  the OUTER one is in the ticket. a whole-file scan for *.py/*.sh names also
  matches install.sh, lib.sh, paths.sh, skill-env.sh, publish-artifact.sh,
  run-checklist.py, sync-extensions.sh, install-tools.sh and uninstall.sh - nine
  names that exist outside tests/ and would each be reported as a stale roster
  line. bounding the slice is what answers it.

  the INNER one is not, and bounding does NOT answer it. inside the slice,
  notify-send.sh and watch.sh appear in two checkers' DESCRIPTIONS - the first
  in check-slack-mention.py's, the second in check-watcher-cwd-rule.py's.
  neither exists under tests/, so a grep of every *.py/*.sh token within the
  correctly bounded slice still reports two stale roster lines on a wholly
  correct repo. so the extraction is anchored to the ENTRY COLUMN - four spaces,
  then the name - rather than to anywhere on the line. a description may name
  any file it likes.

  a file nested deeper than tests/*.py is outside this checker in both
  directions, which matches run-all.sh: its glob is not recursive, so such a
  file is not discovered and is owed no line.

the honest limit, stated rather than discovered later

  this cannot see a roster line that EXISTS and is STALE IN ITS DESCRIPTION. the
  OLY-297 run extended check-run-checklist.py with four new assertions and left
  its line describing only the old ones; a subagent at the merge gate caught
  that and nothing mechanical did. membership is not accuracy and this checker
  does not claim it. what it buys is the other failure: a new checker with no
  line, and a line outliving its checker.

  a pull request touching tests/<checker> was NOT made to require a CLAUDE.md
  edit. it fires on a typo fix, a rename and a whitespace change, which is the
  gate-that-fires-on-correct-runs failure this repo keeps rediscovering.
"""


def fail(message):
    print("check-claude-md-roster: %s" % message)
    return 1


def discovered():
    proc = subprocess.run(
        [RUN_ALL, "list"], capture_output=True, text=True, cwd=REPO
    )
    if proc.returncode != 0:
        return None, "tests/run-all.sh list exited %d: %s" % (
            proc.returncode,
            proc.stderr.strip(),
        )
    names = sorted({line.strip() for line in proc.stdout.splitlines() if line.strip()})
    return names, None


def structure_block(lines):
    index = 0
    while index < len(lines):
        if lines[index].rstrip() == FENCE:
            close = index + 1
            while close < len(lines) and lines[close].rstrip() != FENCE:
                close += 1
            if close >= len(lines):
                return None, (
                    "the fenced block opening at CLAUDE.md:%d is never closed"
                    % (index + 1)
                )
            if index + 1 < close and lines[index + 1].rstrip() == STRUCTURE_HEAD:
                return (index + 1, close), None
            index = close + 1
            continue
        index += 1
    return None, (
        "no fenced block in CLAUDE.md opens with %r, so the repo-structure "
        "block could not be located" % STRUCTURE_HEAD
    )


def roster_slice(lines, block):
    lo, hi = block
    openers = [
        index
        for index in range(lo, hi)
        if lines[index].startswith(SLICE_OPENER)
    ]
    if len(openers) != 1:
        return None, (
            "expected exactly 1 line opening with %r inside the repo-structure "
            "block, found %d%s"
            % (
                SLICE_OPENER,
                len(openers),
                "".join(" (CLAUDE.md:%d)" % (index + 1) for index in openers),
            )
        )
    start = openers[0]
    for index in range(start + 1, hi):
        if SIBLING.match(lines[index]):
            return (start + 1, index), None
    return None, (
        "the tests/ slice opening at CLAUDE.md:%d is never terminated by a "
        "sibling entry at indent 2 before the block closes at CLAUDE.md:%d - "
        "refusing to fall back to the end of the block"
        % (start + 1, hi + 1)
    )


def entries(lines, bounds):
    lo, hi = bounds
    found = []
    for index in range(lo, hi):
        match = ENTRY.match(lines[index])
        if match:
            found.append((index + 1, match.group(1)))
    return found


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    if not os.path.isfile(CLAUDE_MD):
        return fail("%s does not exist" % CLAUDE_MD)

    names, error = discovered()
    if error:
        return fail(error)
    if not names:
        return fail(
            "tests/run-all.sh list discovered no checkers, so every assertion "
            "below would pass vacuously"
        )

    with open(CLAUDE_MD, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    block, error = structure_block(lines)
    if error:
        return fail(error)

    bounds, error = roster_slice(lines, block)
    if error:
        return fail(error)

    rostered = entries(lines, bounds)
    if not rostered:
        return fail(
            "no roster entry found in the tests/ slice at CLAUDE.md:%d-%d, so "
            "every assertion below would pass vacuously" % (bounds[0], bounds[1])
        )

    problems = []

    listed = {name for _, name in rostered}
    for name in names:
        if name not in listed:
            problems.append(
                "tests/%s is discovered by run-all.sh and has no roster line in "
                "CLAUDE.md's tests/ block" % name
            )

    for lineno, name in rostered:
        if not os.path.isfile(os.path.join(REPO, "tests", name)):
            problems.append(
                "CLAUDE.md:%d rosters tests/%s, which does not exist"
                % (lineno, name)
            )

    seen = {}
    for lineno, name in rostered:
        seen.setdefault(name, []).append(lineno)
    for name, linenos in sorted(seen.items()):
        if len(linenos) > 1:
            problems.append(
                "tests/%s has %d roster lines in CLAUDE.md (%s)"
                % (name, len(linenos), ", ".join(str(n) for n in linenos))
            )

    if problems:
        print("check-claude-md-roster: %d problem(s)" % len(problems))
        for problem in problems:
            print("  %s" % problem)
        return 1

    print(
        "check-claude-md-roster: %d discovered checker(s) and %d roster "
        "entr%s agree, over CLAUDE.md:%d-%d"
        % (
            len(names),
            len(rostered),
            "y" if len(rostered) == 1 else "ies",
            bounds[0],
            bounds[1],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
