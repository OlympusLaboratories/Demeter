#!/usr/bin/env python3
"""Pin what rc_discovery answers, since two checkers locate every copy through it."""

import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import profile_discovery
import rc_discovery

RULES = """
rc_discovery.rc_copies, .span and .resolve_shells, driven against planted
trees and a stubbed PATH:

  a file defining the marker                a copy
  a file not defining it                    not a copy
  several copies in one profile             each one a copy
  the copies are sorted within a profile    by entry name
  a FILE named .claude                      skipped though it defines the marker
  a .claude directory                       contributes no copy
  a symlinked file                          skipped even defining the marker
  a directory named like an rc              skipped
  an undecodable file                       skipped, and the walk carries on
  a profile owning no rc                    searched, contributes nothing
  a name with no directory behind it        reported, and not searched
  searched                                  counts profile directories, not
                                            copies
  the recorded line                         the FIRST marker line, its 1-based
                                            number and its text
  nothing under profiles/                   no copies, no problems, searched 0

  span with both anchors present            the slice, inclusive of both
  span with closer=None                     the opener's own line alone
  span with an absent opener                None, and the message names the
                                            opener
  span with an absent closer                None, and the message names the
                                            closer and the opening line number
  a nested closer                           does not close the region: the
                                            anchor is a RAW prefix, so an
                                            indented `}` is not a column-0 `}`
  an anchor is a prefix, not a whole line   a longer line starting with it
                                            still matches
  the closer is sought AFTER the opener     one appearing above it is ignored
  resolve_shells with both on PATH          both returned, nothing reported
  resolve_shells with one missing           the sibling still returned, and one
                                            problem naming the missing shell
  resolve_shells with both missing          an empty list and two problems, the
                                            one state in which a caller would
                                            drive nothing and could still
                                            exit 0
  every problem it reports                  carries the caller's consequence
                                            clause and the shared sentence
                                            calling a skip a pass
  `shells`                                  prints exactly SHELLS, one per
                                            line, nothing else on stdout,
                                            nothing on stderr, and exits 0
  the roster carries at least two shells    the one state in which every
                                            assertion over the list would be
                                            vacuous
  the shell consumer                        invokes `rc_discovery.py shells`
                                            and assigns no shell roster of its
                                            own
  the real repo                             every copy's path exists, defines
                                            the marker at the recorded line,
                                            and yields the helper span

what it is written against:

  two checkers locate every rc copy and every region through this file from the
  day it lands, and nothing would assert what it returns. deleting a guard, or
  inverting the isfile test, would leave both of them green while the set they
  cover silently changed - the same silent-miss failure the roster work exists
  to remove, moved one layer down and made common to both callers.

  resolve_shells arrived later and carries the sharper version of that: it is
  the one place deciding that a missing shell is reported rather than skipped,
  and BOTH of its callers would exit 0 on a box with no zsh if it quietly
  returned the present list and appended nothing. that is the shape the rule
  exists against, so the both-missing case is asserted as its own row - it is
  the one state in which a caller drives nothing at all and could still report
  success.

  the stub replaces shutil.which THROUGH THE MODULE rather than by patching
  shutil itself, because the module is the one knob - the same reason this
  file reaches names() as profile_discovery.names().

  that is check-profile-discovery.py's reason, and it is not a hypothetical
  there: that file exists because eleven checkers trusted profile_discovery.py
  and nothing pinned it, and it shipped with the middle .claude segment
  uncovered for exactly that reason. a second shared helper under tests/
  inherits the hazard on its first commit rather than earning it later.

why the shell consumer is asserted here

  check-publish-artifact.sh is the third caller and the only one that cannot
  import this file, so it reads the roster by SHELLING OUT -
  `rc_discovery.py shells` - the way it already reads the profile list. two
  things follow, and neither is pinned anywhere else.

  THE SUBCOMMAND'S OUTPUT IS A PARSED CONTRACT, not a report. that consumer
  fills an array from it one line at a time, so a header line or a comma-joined
  list would make every element a string no shell is named by - and the
  failure that reaches the output is `bash is not on PATH`, which is a true
  sentence about a false cause. it is driven as a subprocess rather than by
  calling main(), because what the consumer sees is stdout.

  AND THE CONSUMER MUST STILL TAKE THE ROUTE. the list is one fact with one
  owner only while the one caller that cannot import it keeps asking; writing
  the roster down there again restores the original defect in full, with
  nothing comparing the two copies and the suite green either way. so the
  invocation is asserted present and a non-empty shell-array assignment
  asserted absent - check-run-checklist.py's shape, where a flag named by no
  caller is a failure.

  that assertion is deliberately scoped to the ONE NAMED CONSUMER rather than
  written as `no file under tests/ writes down a shell roster`. the general
  form needs a pattern over collection literals naming both shells, and that
  fires on four sites in a CORRECT repo: this file's own absence-combination
  fixture, check-worktree-rcs.py's rule-label tuple, and SHELL_LANGS in both
  *-git-shape.py files, which is a list of fence languages and an unrelated
  fact. four declared exemptions for a two-site roster is the
  fires-on-correct-runs failure, and keying on the NAME instead is a proxy any
  rename defeats.

how it drives the real thing

  rc_discovery resolves profiles/ from profile_discovery.REPO at call time, so
  each case plants a tree under a temporary directory and points that one
  constant at it. that drives the shipped functions rather than a copy of their
  logic, which is the whole point - a test that reimplements the guards cannot
  catch a guard being deleted.

  one knob rather than two is deliberate. both callers used to compute their own
  PROFILES from their own REPO while taking the name list from
  profile_discovery, which agreed only by coincidence; a planted tree is exactly
  where it would not, so the helper reads the one constant names() reads.

  the missing-directory case is what holds the helper to that. it patches
  profile_discovery.names and nothing else, so the helper importing that name
  into its own namespace would leave the patch unseen and the case would assert
  nothing - which is why the helper calls profile_discovery.names() through the
  module rather than binding it at import.

  the last case is the exception and runs against the real repo: it asserts the
  answer is self-consistent rather than asserting a count, because a count is
  the thing that legitimately changes when a profile is added.

what the mutations established, including about this file

  ten mutations were driven against a pristine copy. seven were caught. the
  three that were not are each worth writing down, because two of them are the
  honest answer and one was a defect HERE.

  THE .CLAUDE CASE WAS VACUOUS UNDER ITS OWN NAME. a first draft planted
  .claude/.zshrc and asserted that .claude is skipped - and the walk is ONE
  LEVEL DEEP, so a .claude DIRECTORY never reaches the marker test at all: the
  file test skips it whatever the .claude guard does. deleting that guard left
  the case green. it now plants a FILE named .claude, which is the only shape
  the guard ever bites on, and the directory keeps a case of its own saying
  only what it proves.

  DROPPING THE isfile GUARD IS BEHAVIOUR-PRESERVING, so missing it is correct
  rather than a hole. measured: open() on a directory raises IsADirectoryError,
  which is an OSError, which the decode guard already absorbs - so the entry is
  skipped either way, by the other guard. the guard stays because it states the
  intent at the point of the decision rather than two lines down a traceback,
  but no case here can distinguish it and none pretends to.

  THE DECODE GUARD'S JOB IS NOT `SKIP THIS FILE`, IT IS `DO NOT ABORT THE
  WALK`. replacing its `continue` with `lines = []` is behaviour-preserving too,
  the marker loop then running zero times. so the mutation that means anything
  is removing the try/except, which turns an undecodable dotfile under any
  profile into a UnicodeDecodeError out of rc_copies - a traceback where every
  sibling checker reports a named failure. that is the one driven.
"""

HERE = os.path.dirname(os.path.abspath(__file__))

CONSUMER = "check-publish-artifact.sh"

CONSUMER_READS = re.compile(r'rc_discovery\.py"?\s+shells\b')

CONSUMER_ROSTER = re.compile(r'SHELLS=\(\s*[^)\s]')

MARKER_LINE = "alias freshen='DEFAULT_BRANCH=x && update; wtclean; git status'"


class Suite:
    def __init__(self):
        self.failures = 0
        self.checked = 0

    def ok(self, label, condition, detail=""):
        self.checked += 1
        if not condition:
            self.failures += 1
            print("  fail - %s" % label)
            if detail:
                print("      %s" % detail)


def tree():
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "profiles"), exist_ok=True)
    return root


def using(root):
    profile_discovery.REPO = root


def write(root, profile, entry, body):
    directory = os.path.join(root, "profiles", profile)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, entry)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(body)
    return path


def copies(root):
    problems = []
    found, searched = rc_discovery.rc_copies(problems)
    return found, searched, problems


def check_marker(suite):
    root = tree()
    try:
        using(root)
        write(root, "one", ".zshrc", "export A=1\n%s\nmore\n" % MARKER_LINE)
        write(root, "one", ".bashrc", "nothing interesting\n")
        write(root, "two", ".zshrc.local", "%s\n" % MARKER_LINE)
        found, searched, problems = copies(root)
        where = [copy.where for copy in found]
        suite.ok("a file defining the marker is a copy",
                 "one/.zshrc" in where, repr(where))
        suite.ok("a file not defining it is not a copy",
                 "one/.bashrc" not in where, repr(where))
        suite.ok("a second profile's copy is found",
                 "two/.zshrc.local" in where, repr(where))
        suite.ok("searched counts profile directories",
                 searched == 2, repr(searched))
        suite.ok("no problems on a clean planted tree",
                 problems == [], repr(problems))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_several_in_one_profile(suite):
    root = tree()
    try:
        using(root)
        for entry in (".zprofile", ".bashrc", ".zshrc"):
            write(root, "one", entry, "%s\n" % MARKER_LINE)
        found, searched, _problems = copies(root)
        where = [copy.where for copy in found]
        suite.ok("every copy in one profile is found",
                 len(where) == 3, repr(where))
        suite.ok("the copies are sorted by entry name",
                 where == sorted(where), repr(where))
        suite.ok("searched counts the profile once",
                 searched == 1, repr(searched))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_guards(suite):
    root = tree()
    try:
        using(root)
        real = write(root, "one", ".zshrc", "%s\n" % MARKER_LINE)
        write(root, "one", os.path.join(".claude", ".zshrc"),
              "%s\n" % MARKER_LINE)
        os.symlink(real, os.path.join(root, "profiles", "one", ".linkedrc"))
        os.makedirs(os.path.join(root, "profiles", "one", ".dirrc"),
                    exist_ok=True)
        with open(os.path.join(root, "profiles", "one", ".binrc"), "wb") as fh:
            fh.write(b"\xff\xfe\x00 alias freshen=\n")

        write(root, "two", ".claude", "%s\n" % MARKER_LINE)
        write(root, "two", ".zshrc", "%s\n" % MARKER_LINE)

        found, searched, problems = copies(root)
        where = [copy.where for copy in found]
        suite.ok("a file named .claude is skipped though it defines the marker",
                 "two/.claude" not in where, repr(where))
        suite.ok("a .claude directory contributes no copy",
                 not any(one.startswith("one/.claude") for one in where),
                 repr(where))
        suite.ok("a symlinked file is skipped even defining the marker",
                 "one/.linkedrc" not in where, repr(where))
        suite.ok("a directory named like an rc is skipped",
                 "one/.dirrc" not in where, repr(where))
        suite.ok("an undecodable file is skipped",
                 "one/.binrc" not in where, repr(where))
        suite.ok("the real copies beside them are still found",
                 where == ["one/.zshrc", "two/.zshrc"], repr(where))
        suite.ok("skipping reports no problem",
                 problems == [], repr(problems))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_profiles_without_copies(suite):
    root = tree()
    try:
        using(root)
        write(root, "one", ".zshrc", "%s\n" % MARKER_LINE)
        os.makedirs(os.path.join(root, "profiles", "bare"), exist_ok=True)
        found, searched, problems = copies(root)
        suite.ok("a profile owning no rc contributes nothing",
                 [copy.where for copy in found] == ["one/.zshrc"],
                 repr([copy.where for copy in found]))
        suite.ok("a profile owning no rc is still searched",
                 searched == 2, repr(searched))
        suite.ok("a profile owning no rc is not a problem",
                 problems == [], repr(problems))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_missing_directory(suite):
    root = tree()
    try:
        using(root)
        write(root, "one", ".zshrc", "%s\n" % MARKER_LINE)
        os.makedirs(os.path.join(root, "profiles", "ghost"), exist_ok=True)
        original = profile_discovery.names
        profile_discovery.names = lambda: ["one", "ghost", "never"]
        try:
            found, searched, problems = copies(root)
        finally:
            profile_discovery.names = original
        suite.ok("a name with no directory behind it is reported",
                 any("never" in one for one in problems), repr(problems))
        suite.ok("that name is not counted as searched",
                 searched == 2, repr(searched))
        suite.ok("the real copy is still found",
                 [copy.where for copy in found] == ["one/.zshrc"],
                 repr([copy.where for copy in found]))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_recorded_line(suite):
    root = tree()
    try:
        using(root)
        write(root, "one", ".zshrc",
              "first\nsecond\n%s\ntail\n%s\n" % (MARKER_LINE, MARKER_LINE))
        found, _searched, _problems = copies(root)
        suite.ok("exactly one copy for a file with two marker lines",
                 len(found) == 1, repr([copy.where for copy in found]))
        copy = found[0]
        suite.ok("the recorded number is 1-based and the FIRST marker line",
                 copy.number == 3, repr(copy.number))
        suite.ok("the recorded text is that line",
                 copy.text == MARKER_LINE, repr(copy.text))
        suite.ok("lines carries the whole file",
                 copy.lines[0] == "first", repr(copy.lines[:2]))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_empty(suite):
    root = tree()
    try:
        using(root)
        found, searched, problems = copies(root)
        suite.ok("nothing under profiles/ finds no copy", found == [],
                 repr(found))
        suite.ok("nothing under profiles/ searches nothing", searched == 0,
                 repr(searched))
        suite.ok("nothing under profiles/ is not a problem here",
                 problems == [], repr(problems))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_span(suite):
    lines = "a\nopen x\nbody\nclose y\ntail\nclose z".split("\n")
    text, problem = rc_discovery.span(lines, "open", "close")
    suite.ok("span returns the slice inclusive of both anchors",
             text == "open x\nbody\nclose y", repr(text))
    suite.ok("a located span reports no problem", problem is None,
             repr(problem))

    text, problem = rc_discovery.span(lines, "open", None)
    suite.ok("closer=None is the opener's own line alone",
             text == "open x", repr(text))
    suite.ok("closer=None reports no problem", problem is None, repr(problem))

    text, problem = rc_discovery.span(lines, "absent", "close")
    suite.ok("an absent opener yields no text", text is None, repr(text))
    suite.ok("an absent opener is named in the message",
             problem is not None and "'absent'" in problem, repr(problem))

    text, problem = rc_discovery.span(lines, "open", "missing")
    suite.ok("an absent closer yields no text", text is None, repr(text))
    suite.ok("an absent closer is named in the message",
             problem is not None and "'missing'" in problem, repr(problem))
    suite.ok("an absent closer names the opening line number",
             problem is not None and "line 2" in problem, repr(problem))


def check_span_raw_prefix(suite):
    lines = "go() {\n  if x; then\n    }\n  fi\n}\nafter".split("\n")
    text, problem = rc_discovery.span(lines, "go() {", "}")
    suite.ok("an indented closer does not close the region",
             text == "go() {\n  if x; then\n    }\n  fi\n}", repr(text))
    suite.ok("the column-0 closer case reports no problem", problem is None,
             repr(problem))

    lines = ': "${WT_ROOT:=.claude/worktrees}"\nmid\n: "${WT_STALE_DAYS:=90}"'.split("\n")
    text, _problem = rc_discovery.span(
        lines, ': "${WT_ROOT:=', ': "${WT_STALE_DAYS:=')
    suite.ok("an anchor is a prefix rather than a whole line",
             text is not None and text.count("\n") == 2, repr(text))

    lines = "close early\nopen x\nbody\nclose y".split("\n")
    text, _problem = rc_discovery.span(lines, "open", "close")
    suite.ok("a closer above the opener is ignored",
             text == "open x\nbody\nclose y", repr(text))


def check_shells(suite):
    original = rc_discovery.shutil.which
    try:
        for absent in ((), ("zsh",), ("bash",), ("bash", "zsh")):
            rc_discovery.shutil.which = (
                lambda name, _gone=absent: None if name in _gone else "/bin/" + name)
            problems = []
            present = rc_discovery.resolve_shells(problems, "NOTHING RAN")
            want = [s for s in rc_discovery.SHELLS if s not in absent]
            suite.ok("absent=%r returns the present shells" % (absent,),
                     present == want, "%r vs %r" % (present, want))
            suite.ok("absent=%r reports one problem per absent shell" % (absent,),
                     len(problems) == len(absent), repr(problems))
            for shell in absent:
                suite.ok("absent=%r names %s" % (absent, shell),
                         any(problem.startswith(shell + " is not on PATH")
                             for problem in problems), repr(problems))
            suite.ok("absent=%r splices the caller's consequence" % (absent,),
                     all("NOTHING RAN" in problem for problem in problems),
                     repr(problems))
            suite.ok("absent=%r calls a skip a pass rather than a skip"
                     % (absent,),
                     all("reads as a pass" in problem for problem in problems),
                     repr(problems))
    finally:
        rc_discovery.shutil.which = original


def check_shells_subcommand(suite):
    suite.ok("the roster carries at least two shells, or every assertion "
             "over it is vacuous",
             len(rc_discovery.SHELLS) >= 2, repr(rc_discovery.SHELLS))
    run = subprocess.run(
        [sys.executable, os.path.join(HERE, "rc_discovery.py"), "shells"],
        capture_output=True, text=True)
    suite.ok("`shells` exits 0", run.returncode == 0, repr(run.returncode))
    suite.ok("`shells` prints exactly the roster, one per line",
             run.stdout.splitlines() == list(rc_discovery.SHELLS),
             repr(run.stdout))
    suite.ok("`shells` prints nothing on stderr", run.stderr == "",
             repr(run.stderr))


def check_shell_consumer(suite):
    path = os.path.join(HERE, CONSUMER)
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().split("\n")
    except OSError as error:
        suite.ok("%s is readable" % CONSUMER, False, str(error))
        return
    suite.ok("%s reads the roster from this helper" % CONSUMER,
             any(CONSUMER_READS.search(text) for text in lines),
             "no `rc_discovery.py shells` invocation")
    wrote = [number for number, text in enumerate(lines, 1)
             if CONSUMER_ROSTER.search(text)]
    suite.ok("%s writes down no shell roster of its own" % CONSUMER,
             not wrote,
             "line(s) %s assign a non-empty shell array" % (wrote,))


def check_real_repo(suite):
    using(REPO)
    problems = []
    found, searched = rc_discovery.rc_copies(problems)
    suite.ok("the real repo reports no discovery problem", problems == [],
             repr(problems))
    suite.ok("the real repo searched at least one profile", searched >= 1,
             repr(searched))
    suite.ok("the real repo has at least two rc copies", len(found) >= 2,
             repr([copy.where for copy in found]))
    for copy in found:
        path = os.path.join(REPO, "profiles", copy.where)
        suite.ok("%s exists" % copy.where, os.path.isfile(path))
        suite.ok("%s defines the marker at the recorded line" % copy.where,
                 copy.lines[copy.number - 1] == copy.text
                 and copy.text.startswith(rc_discovery.MARKER),
                 repr(copy.text[:40]))
        text, problem = rc_discovery.span(copy.lines,
                                          *rc_discovery.HELPER_SPAN)
        suite.ok("%s yields the helper span" % copy.where,
                 text is not None and problem is None, repr(problem))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    original = profile_discovery.REPO
    suite = Suite()
    try:
        check_marker(suite)
        check_several_in_one_profile(suite)
        check_guards(suite)
        check_profiles_without_copies(suite)
        check_missing_directory(suite)
        check_recorded_line(suite)
        check_empty(suite)
        check_span(suite)
        check_span_raw_prefix(suite)
        check_shells(suite)
        check_shells_subcommand(suite)
        check_shell_consumer(suite)
        check_real_repo(suite)
    finally:
        profile_discovery.REPO = original

    if suite.failures:
        print("check-rc-discovery: %d of %d checks failed"
              % (suite.failures, suite.checked))
        return 1
    print("check-rc-discovery: %d checks passed" % suite.checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
