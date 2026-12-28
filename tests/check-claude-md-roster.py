#!/usr/bin/env python3

import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROSTER_DOC = "tests/CLAUDE.md"
RUN_ALL = os.path.join(REPO, "tests", "run-all.sh")

FENCE = "```"
ROSTER_HEAD = "tests/"
ENTRY = re.compile(r"^ {2}([A-Za-z0-9_.-]+\.(?:py|sh))(?:\s|$)")

RULES = """
tests/check-claude-md-roster.py - the roster in tests/CLAUDE.md, asserted in
both directions and derived from run-all.sh rather than written down here.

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
  comparison gets wrong: five entries - check_link_roots.py,
  profile_discovery.py, rc_discovery.py, skip_unless_os.sh and run-all.sh
  itself - are legitimately rostered and legitimately not discovered, four being
  declared HELPERS and the fifth the entry point. run-all.sh's own discover()
  is every tests/*.py and *.sh minus itself minus HELPERS, so that union is
  exactly "exists under tests/". the existence form is used because it needs no
  second parse of run-all.sh's internals and it is the property as stated.

how the roster is found

  the one fenced block in tests/CLAUDE.md whose first content line is tests/.
  the closing fence ends it. a block that is never closed, a missing or repeated
  block, a block with no entry, and zero discovered checkers are errors: each is
  a state in which the assertions here would pass vacuously.

  an entry is two spaces, then the name. the extraction is anchored to that
  column rather than to anywhere on the line, because a description may name any
  file it likes: notify-send.sh and watch.sh appear in two of them, and neither
  exists under tests/.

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

  a pull request touching tests/<checker> was NOT made to require a roster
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


def roster_block(lines):
    blocks = []
    index = 0
    while index < len(lines):
        if lines[index].rstrip() != FENCE:
            index += 1
            continue
        close = index + 1
        while close < len(lines) and lines[close].rstrip() != FENCE:
            close += 1
        if close >= len(lines):
            return None, "the fenced block opening at %s:%d is never closed" % (
                ROSTER_DOC,
                index + 1,
            )
        if index + 1 < close and lines[index + 1].rstrip() == ROSTER_HEAD:
            blocks.append((index + 2, close))
        index = close + 1
    if len(blocks) != 1:
        return None, "expected exactly 1 fenced block in %s opening with %r, found %d" % (
            ROSTER_DOC,
            ROSTER_HEAD,
            len(blocks),
        )
    return blocks[0], None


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

    path = os.path.join(REPO, ROSTER_DOC)
    if not os.path.isfile(path):
        return fail("%s does not exist" % path)

    names, error = discovered()
    if error:
        return fail(error)
    if not names:
        return fail(
            "tests/run-all.sh list discovered no checkers, so every assertion "
            "below would pass vacuously"
        )

    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    bounds, error = roster_block(lines)
    if error:
        return fail(error)

    rostered = entries(lines, bounds)
    if not rostered:
        return fail(
            "no roster entry found at %s:%d-%d, so every assertion below would "
            "pass vacuously" % (ROSTER_DOC, bounds[0] + 1, bounds[1])
        )

    problems = []

    listed = {name for _, name in rostered}
    for name in names:
        if name not in listed:
            problems.append(
                "tests/%s is discovered by run-all.sh and has no roster line in "
                "%s" % (name, ROSTER_DOC)
            )

    for lineno, name in rostered:
        if not os.path.isfile(os.path.join(REPO, "tests", name)):
            problems.append(
                "%s:%d rosters tests/%s, which does not exist"
                % (ROSTER_DOC, lineno, name)
            )

    seen = {}
    for lineno, name in rostered:
        seen.setdefault(name, []).append(lineno)
    for name, linenos in sorted(seen.items()):
        if len(linenos) > 1:
            problems.append(
                "tests/%s has %d roster lines in %s (%s)"
                % (name, len(linenos), ROSTER_DOC, ", ".join(str(n) for n in linenos))
            )

    if problems:
        print("check-claude-md-roster: %d problem(s)" % len(problems))
        for problem in problems:
            print("  %s" % problem)
        return 1

    print(
        "check-claude-md-roster: %d discovered checker(s) and %d roster "
        "entr%s agree, over %s:%d-%d"
        % (
            len(names),
            len(rostered),
            "y" if len(rostered) == 1 else "ies",
            ROSTER_DOC,
            bounds[0] + 1,
            bounds[1],
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
