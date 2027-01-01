#!/usr/bin/env python3

import glob
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "profiles", "check-transform.py")
SKILL = "skills/sample/SKILL.md"

RULES = """
check-transform.py's profile-only sections: a passage one profile carries and another
does not, inside a file whose every other line stays enforced.

the parser, driven directly:

  a well-formed section              is returned with the profiles its tags expand to
  work                               expands to work_darwin and work_linux
  a section opened inside another    is an error naming the outer section's line
  an unknown tag                     is an error naming the tag
  no tag at all                      is an error
  a section whose tags exclude the   is an error: a home section in a work copy is a
  copy it sits in                    passage no comparison would ever strip
  an unclosed section                is an error naming the opening line
  a close with no open               is an error
  # and // leaders                   open and close a section as <!-- --> does
  <!-- without --> on its line,      is a malformed marker: an unclosed HTML comment
  or # / // ending in -->            hides the rest of the file when rendered

the stripper:

  a section excluding the other      is removed, markers included, and reports that
  side                               it removed something
  a section including it             is kept, markers included

the real script over a throwaway profile tree:

  a home-only section in home        check exits 0: the rest of the file is enforced
                                     and matches
  a home-only section plus a stray   check exits 1 and says its line number counts
  difference outside it              the text with the sections removed
  a home section in the work copy    check exits 1 and reports MARKER with the line
  work_darwin / work_linux sections  the work pair compares clean
  derive <path>                      drops work-only sections from what it prints
  derive <path> --apply on a home    refuses and writes nothing, since the derived
  copy with home-only sections       text has none of them
  ... --force                        overwrites and says how many it discarded

the real repository, read-only:

  fix-linear and fix-freeform        carry the close-out step in every profile that ships
                                     its own skills. it tells the run to do what is left
                                     itself before it reports, names the closing line once,
                                     for a run that leaves the user nothing to do, and
                                     gives every other run a different last line
  their ticket-filing paragraphs     sit inside a home-only section in a home copy,
                                     and appear in no other copy
  autopilot/filing.md                ships in a home copy only, states each filing rule,
                                     and is named by both fix skills and autopilot, only
                                     inside home-only sections
  their work report paragraph        appears in every work copy and in no home copy
"""


class Suite:
    def __init__(self):
        self.failures = 0
        self.checked = 0

    def ok(self, label, condition, detail=""):
        self.checked += 1
        if not condition:
            self.failures += 1
            print("FAIL  %s" % label)
            if detail != "":
                print("        %s" % detail)

    def report(self, name):
        if self.failures:
            print("%s: %d of %d checks failed" % (name, self.failures, self.checked))
            return 1
        print("%s: %d checks passed" % (name, self.checked))
        return 0


def load():
    spec = importlib.util.spec_from_file_location("check_transform", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = load()
WORK = MODULE.PROFILES["work_darwin"]
LINUX = MODULE.PROFILES["work_linux"]
HOME = MODULE.PROFILES["home_darwin"]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def read(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return None


def errors_of(module, text, profile):
    return module.parse_sections(text, profile)[1]


def parser_checks(suite, module):
    text = "a\n<!-- profile-only: home -->\nb\n<!-- end profile-only -->\nc"
    sections, errors = module.parse_sections(text, "home_darwin")
    suite.ok("a well-formed section parses", errors == [] and len(sections) == 1,
             (sections, errors))
    suite.ok("and spans its marker lines", sections and sections[0][:2] == (1, 3), sections)

    sections, errors = module.parse_sections(
        "<!-- profile-only: work -->\nx\n<!-- end profile-only -->", "work_linux")
    suite.ok("work expands to both work profiles",
             errors == [] and sections[0][2] == {"work_darwin", "work_linux"},
             (sections, errors))

    errors = errors_of(module, "# profile-only: home\n# profile-only: home\n"
                       "# end profile-only\n", "home_darwin")
    suite.ok("a nested section is an error naming the outer line",
             any("line 1" in reason for _l, reason in errors), errors)

    errors = errors_of(module, "<!-- profile-only: pi -->\n<!-- end profile-only -->",
                       "home_darwin")
    suite.ok("an unknown tag is an error naming it",
             any("pi" in reason for _l, reason in errors), errors)

    errors = errors_of(module, "<!-- profile-only: -->\n<!-- end profile-only -->",
                       "home_darwin")
    suite.ok("a section with no tag is an error", errors != [], errors)

    errors = errors_of(module, "<!-- profile-only: home -->\n<!-- end profile-only -->",
                       "work_darwin")
    suite.ok("a home section in a work copy is an error",
             any("work_darwin" in reason for _l, reason in errors), errors)

    errors = errors_of(module, "x\n// profile-only: home\ny", "home_darwin")
    suite.ok("an unclosed section is an error naming its line",
             errors == [(2, "the section is never closed")], errors)

    errors = errors_of(module, "# end profile-only", "home_darwin")
    suite.ok("a close with no open is an error", errors != [], errors)

    errors = errors_of(module, "<!-- profile-only: home\nx\n<!-- end profile-only -->",
                       "home_darwin")
    suite.ok("an HTML open without --> is a malformed marker",
             any(line == 1 and "malformed" in reason for line, reason in errors), errors)

    errors = errors_of(module, "<!-- profile-only: home -->\nx\n<!-- end profile-only",
                       "home_darwin")
    suite.ok("an HTML close without --> is a malformed marker",
             any(line == 3 and "malformed" in reason for line, reason in errors), errors)

    errors = errors_of(module, "# profile-only: home -->\nx\n# end profile-only",
                       "home_darwin")
    suite.ok("a # marker ending in --> is a malformed marker",
             any(line == 1 and "malformed" in reason for line, reason in errors), errors)

    sections, errors = module.parse_sections(
        "// profile-only: home_darwin\nz\n// end profile-only", "home_darwin")
    suite.ok("the // leader works", errors == [] and len(sections) == 1, errors)

    text = "a\n# profile-only: home\nb\n# end profile-only\nc"
    sections, _errors = module.parse_sections(text, "home_darwin")
    stripped, removed = module.strip_sections(text, sections, "work_darwin")
    suite.ok("a section excluding the other side is removed with its markers",
             stripped == "a\nc" and removed, (stripped, removed))
    stripped, removed = module.strip_sections(text, sections, "home_darwin")
    suite.ok("a section including the other side is kept",
             stripped == text and not removed, (stripped, removed))


BASE_WORK = "# Sample\n\nOpen an MR on GitLab.\n\n## Rules\n"
BASE_HOME = "# Sample\n\nOpen a PR on GitHub.\n\n## Rules\n"
HOME_WITH_SECTION = ("# Sample\n\nOpen a PR on GitHub.\n\n<!-- profile-only: home -->\n"
                     "## Close out\n\nHome only.\n\n<!-- end profile-only -->\n## Rules\n")
WORK_WITH_SECTION = ("# Sample\n\n<!-- profile-only: work -->\nWork only.\n"
                     "<!-- end profile-only -->\nOpen an MR on GitLab.\n\n## Rules\n")


def build(root, work, home, linux=None):
    shutil.rmtree(os.path.join(root, "profiles"), ignore_errors=True)
    os.makedirs(os.path.join(root, "profiles"), exist_ok=True)
    shutil.copy(SCRIPT, os.path.join(root, "profiles", "check-transform.py"))
    write(os.path.join(root, WORK, SKILL), work)
    write(os.path.join(root, LINUX, SKILL), work if linux is None else linux)
    write(os.path.join(root, HOME, SKILL), home)


def run(root, *args):
    result = subprocess.run(
        [sys.executable, os.path.join(root, "profiles", "check-transform.py")] + list(args),
        capture_output=True, text=True)
    return result.returncode, result.stdout, result.stderr


def end_to_end(suite, root):
    build(root, BASE_WORK, HOME_WITH_SECTION)
    code, out, err = run(root, "check", "--quiet")
    suite.ok("a home-only section in home compares clean", code == 0, out + err)

    build(root, BASE_WORK, HOME_WITH_SECTION.replace("## Rules", "## Rule"))
    code, out, _err = run(root, "check", "--quiet")
    suite.ok("a difference outside the section is still drift", code == 1, out)
    suite.ok("and its line number says the sections were removed",
             "counted with the profile-only sections removed" in out, out)

    build(root, BASE_WORK.replace("## Rules", "<!-- profile-only: home -->\nx\n"
                                  "<!-- end profile-only -->\n## Rules"), BASE_HOME)
    code, out, _err = run(root, "check", "--quiet")
    suite.ok("a home section in the work copy fails the check", code == 1, out)
    suite.ok("and is reported as MARKER", "MARKER  work_darwin  " + SKILL in out, out)

    darwin = BASE_WORK.replace("## Rules", "<!-- profile-only: work_darwin -->\nbsd\n"
                               "<!-- end profile-only -->\n## Rules")
    linux = BASE_WORK.replace("## Rules", "<!-- profile-only: work_linux -->\ngnu\n"
                              "<!-- end profile-only -->\n## Rules")
    build(root, darwin, BASE_HOME, linux)
    code, out, err = run(root, "check", "--quiet")
    suite.ok("per-machine work sections compare clean", code == 0, out + err)

    build(root, WORK_WITH_SECTION, BASE_HOME)
    code, out, err = run(root, "check", "--quiet")
    suite.ok("a work-only section in work compares clean against home", code == 0,
             out + err)
    code, out, _err = run(root, "derive", SKILL)
    suite.ok("derive drops work-only sections", out == BASE_HOME, out)

    build(root, BASE_WORK, HOME_WITH_SECTION)
    target = os.path.join(root, HOME, SKILL)
    code, out, err = run(root, "derive", SKILL, "--apply")
    suite.ok("derive --apply refuses a home copy with home-only sections", code == 1, err)
    suite.ok("and writes nothing", read(target) == HOME_WITH_SECTION, read(target))
    suite.ok("and says how many sections it would drop", "1 home-only section" in err, err)

    code, out, err = run(root, "derive", SKILL, "--apply", "--force")
    suite.ok("--force overwrites", code == 0 and read(target) == BASE_HOME, err)
    suite.ok("and says what it discarded", "discarding 1 home-only section" in out, out)


FILING = ("**File what this run found and did not fix**", "You may change other projects")
FILING_FILE = "filing.md"
FILING_RULES = ("~/.claude/pause-state/<repo>.found.md", "Never write a secret value",
                "Search for the same root cause", "It was declined. File nothing",
                "Never reopen it", "at most five tickets in one run",
                "carries `found in passing`. File at most one", "state type `triage`",
                "**Repo:** <owner/name>", "`needs human`", "leave every line where it is",
                "cannot be finished, or cannot run, until the problem is fixed",
                "state type `backlog`", "`Initiative` label of the ticket it blocks",
                "it blocks each of those tickets", "do not apply to a blocker",
                "take both from the one with the lowest phase",
                "link the subtask that waits, never the parent",
                "still in Triage, also move it to the backlog",
                "a Low problem that blocks no ticket of an initiative",
                "the evidence shows it happening, not only code that allows it",
                "In doubt between Medium and Low, it is Low")
CLOSING = "you can close this session"
CLOSING_RULES = ("**Do what is left yourself before you report it**",
                 "**Before the last line, list what is left for me**, with every step that an "
                 "earlier report in this run named and that is still open.",
                 '**Nothing left:** end your reply with exactly "%s" on its own line.' % CLOSING,
                 "**Anything left, or you are not sure:** never say that I can close the session.",
                 'exactly "keep this session open: the steps above are yours to do" on its own line.')
REPORT = "Report in this order: what you changed, and anything I need to do."


def in_home_section(text, tag, needle):
    sections, _errors = MODULE.parse_sections(text, tag)
    return all(any(start < line < end and not profiles & MODULE.SECTION_TAGS["work"]
                   for start, end, profiles in sections)
               for line, content in enumerate(text.split("\n")) if needle in content)


def filing_file(suite, profile, tag):
    skills = os.path.join(REPO, "profiles", profile, ".claude", "skills")
    home = tag in MODULE.SECTION_TAGS["home"]
    rules = read(os.path.join(skills, "autopilot", FILING_FILE))
    suite.ok("%s %s autopilot/%s" % (profile, "ships" if home else "ships no", FILING_FILE),
             (rules is not None) == home, skills)
    for needle in FILING_RULES if home else ():
        suite.ok("%s %s carries %r" % (profile, FILING_FILE, needle),
                 needle in (rules or ""), skills)
    for skill, named in (("fix-linear", 2), ("fix-freeform", 2), ("autopilot", 3)):
        want = named if home else 0
        folder = os.path.join(skills, skill)
        texts = [read(path) or "" for path in sorted(glob.glob(os.path.join(folder, "*.md")))
                 if os.path.basename(path) != FILING_FILE]
        suite.ok("%s %s names %s %d time(s)" % (profile, skill, FILING_FILE, want),
                 sum(text.count(FILING_FILE) for text in texts) == want, folder)
        if home:
            suite.ok("%s %s names it only in home-only sections" % (profile, skill),
                     all(in_home_section(text, tag, FILING_FILE) for text in texts), folder)


def real_repo(suite):
    profiles = discover("skills")
    suite.ok("a profile ships its own skills", profiles != [], vacuous("skills"))
    tags = {path.split("/")[1]: tag for tag, path in MODULE.PROFILES.items()}
    for profile in profiles:
        tag = tags.get(profile)
        suite.ok("%s is a profile check-transform.py compares" % profile, tag is not None)
        for skill, heading in (("fix-linear", "## Step 7: Close Out the Run"),
                               ("fix-freeform", "## Step 6: Close Out the Run")):
            path = os.path.join(REPO, "profiles", profile, ".claude", "skills", skill,
                                "SKILL.md")
            text = read(path) or ""
            label = "%s %s" % (profile, skill)
            suite.ok(label + " carries the close-out step", heading in text, path)
            for needle in CLOSING_RULES:
                suite.ok("%s carries %r" % (label, needle), needle in text, path)
            suite.ok(label + " names the closing line once", text.count(CLOSING) == 1, path)
            if tag in MODULE.SECTION_TAGS["home"]:
                suite.ok(label + " carries no work report", REPORT not in text, path)
            else:
                suite.ok(label + " carries the work report", REPORT in text, path)
            for needle in FILING:
                if tag in MODULE.SECTION_TAGS["home"]:
                    suite.ok("%s keeps %r in a home-only section" % (label, needle),
                             needle in text and in_home_section(text, tag, needle), path)
                else:
                    suite.ok("%s carries no %r" % (label, needle), needle not in text, path)
        filing_file(suite, profile, tag)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    suite = Suite()
    module = MODULE
    for name in ("parse_sections", "strip_sections", "marker_errors", "SECTION_TAGS"):
        suite.ok("%s exists" % name, hasattr(module, name))
    if suite.failures:
        return suite.report("check-transform-sections")

    parser_checks(suite, module)
    with tempfile.TemporaryDirectory() as root:
        end_to_end(suite, root)
    real_repo(suite)
    return suite.report("check-transform-sections")


if __name__ == "__main__":
    sys.exit(main())
