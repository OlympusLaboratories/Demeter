#!/usr/bin/env python3
"""Pin what profile_discovery answers, since twelve checkers trust it."""

import os
import shutil
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import profile_discovery

RULES = """
profile_discovery.discover and .names, driven against planted trees:

  a profile owning the capability           discovered
  a profile owning a different capability   not discovered
  several capabilities, all owned           discovered
  several capabilities, one missing         not discovered
  a symlinked profile directory             not discovered
  a symlinked .claude                       not discovered
  a symlinked capability directory          not discovered
  a file capability (instructions)          discovered when the file is real
  a symlinked .claude/CLAUDE.md             not discovered
  a nested file capability (agents)         discovered when every segment is
                                            real; not through a symlinked
                                            skills/, nor without the file
  a DIRECTORY named CLAUDE.md               not discovered
  vacuous() for a file capability           names the file, not the capability
  a file where a profile directory goes     not discovered
  nothing under profiles/                   empty, not an error here
  an unknown capability                     raises
  no capability at all                      raises
  names()                                   every profile directory, symlinks
                                            and capability-less ones included
  names()                                   no dotfile, no __pycache__, no
                                            loose file
  merge_claim_label, a non-empty value       returned stripped
  merge_claim_label, an empty value          '' - the absent case, not an error
  merge_claim_label, no such key             raises
  merge_claim_label, the key twice           raises
  merge_claim_label, not a string literal    raises
  merge_claim_label, no skill-env.sh         raises
  merge_claim_label, the real repo           every scripts profile answers,
                                            and at least one answers ''
  unreadable_skills                         names a file in a skill that cannot
                                            be opened, and no other file
  the real repo                             every discovered profile owns the
                                            capability it was discovered for

what it is written against:

  this file is the one owner of the profile roster for twelve checkers, and
  for a while nothing asserted what it returned. deleting either link guard,
  or inverting the isdir test, left all twelve green while the set they
  covered silently changed - the same silent-miss failure the roster work
  exists to remove, moved one layer down and made common to every caller.

  it shipped with the middle segment uncovered for exactly that reason: the
  profile directory and .claude/<capability> were link-checked and the .claude
  between them was not, so a profile holding one .claude symlink counted as
  owning real copies of everything. a review found it; no test could.

how it drives the real thing

  profile_discovery resolves profiles/ from REPO, a module global, so each
  case plants a tree under a temporary directory and points REPO at it. that
  drives the shipped functions rather than a copy of their logic, which is the
  whole point - a test that reimplements the guards cannot catch a guard being
  deleted.

  the last case is the exception and runs against the real repo: it asserts the
  answer is self-consistent rather than asserting a count, because a count is
  the thing that legitimately changes when a profile is added.
"""


class Suite:
    def __init__(self):
        self.failures = 0
        self.checked = 0

    def ok(self, label, condition, detail=""):
        self.checked += 1
        if not condition:
            self.failures += 1
            print("  fail — %s" % label)
            if detail:
                print("      %s" % detail)


def plant(root, profile, capabilities, claude_link=None, profile_link=None):
    if profile_link is not None:
        os.symlink(profile_link, os.path.join(root, "profiles", profile))
        return
    base = os.path.join(root, "profiles", profile, ".claude")
    if claude_link is not None:
        os.makedirs(os.path.dirname(base), exist_ok=True)
        os.symlink(claude_link, base)
        return
    os.makedirs(base, exist_ok=True)
    for capability in capabilities:
        name = profile_discovery.FILES.get(capability)
        if name is None:
            os.makedirs(os.path.join(base, capability), exist_ok=True)
            continue
        os.makedirs(os.path.dirname(os.path.join(base, name)), exist_ok=True)
        with open(os.path.join(base, name), "w") as handle:
            handle.write("planted\n")


def tree():
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "profiles"), exist_ok=True)
    return root


def using(root):
    profile_discovery.REPO = root


def check_capability(suite):
    root = tree()
    try:
        using(root)
        plant(root, "owns_skills", ["skills"])
        plant(root, "owns_hooks", ["hooks"])
        plant(root, "owns_both", ["hooks", "scripts"])
        suite.ok("a profile owning the capability is discovered",
                 profile_discovery.discover("skills") == ["owns_skills"],
                 repr(profile_discovery.discover("skills")))
        suite.ok("a profile owning another capability is not discovered",
                 "owns_hooks" not in profile_discovery.discover("skills"))
        suite.ok("several capabilities, all owned, is discovered",
                 profile_discovery.discover("hooks", "scripts") == ["owns_both"],
                 repr(profile_discovery.discover("hooks", "scripts")))
        suite.ok("several capabilities, one missing, is not discovered",
                 "owns_hooks" not in
                 profile_discovery.discover("hooks", "scripts"))
        suite.ok("discovery is sorted",
                 profile_discovery.discover("hooks") ==
                 sorted(profile_discovery.discover("hooks")))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_file_capability(suite):
    root = tree()
    try:
        using(root)
        plant(root, "owns_instructions", ["instructions"])
        plant(root, "owns_skills", ["skills"])
        plant(root, "owns_each", ["instructions", "skills"])
        name = profile_discovery.FILES["instructions"]

        found = profile_discovery.discover("instructions")
        suite.ok("a profile owning .claude/%s is discovered" % name,
                 "owns_instructions" in found, repr(found))
        suite.ok("a profile owning only skills is not discovered as "
                 "instructions", "owns_skills" not in found, repr(found))
        suite.ok("instructions and skills together is discovered",
                 profile_discovery.discover("instructions", "skills") ==
                 ["owns_each"],
                 repr(profile_discovery.discover("instructions", "skills")))

        linked = os.path.join(root, "profiles", "linked_file", ".claude")
        os.makedirs(linked, exist_ok=True)
        os.symlink(os.path.join(root, "profiles", "owns_instructions",
                                ".claude", name),
                   os.path.join(linked, name))
        found = profile_discovery.discover("instructions")
        suite.ok("a symlinked .claude/%s is not discovered" % name,
                 "linked_file" not in found, repr(found))

        asdir = os.path.join(root, "profiles", "dir_not_file", ".claude", name)
        os.makedirs(asdir, exist_ok=True)
        found = profile_discovery.discover("instructions")
        suite.ok("a directory named %s is not discovered" % name,
                 "dir_not_file" not in found, repr(found))

        suite.ok("vacuous() names the file, not the capability",
                 ".claude/%s" % name in profile_discovery.vacuous(
                     "instructions"),
                 profile_discovery.vacuous("instructions"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_nested_file_capability(suite):
    root = tree()
    try:
        using(root)
        plant(root, "owns_agents", ["agents"])
        plant(root, "skills_only", ["skills"])
        linked = os.path.join(root, "profiles", "linked_skills", ".claude")
        os.makedirs(linked, exist_ok=True)
        os.symlink(os.path.join(root, "profiles", "owns_agents", ".claude",
                                "skills"),
                   os.path.join(linked, "skills"))
        found = profile_discovery.discover("agents")
        suite.ok("a profile owning .claude/%s is discovered"
                 % profile_discovery.FILES["agents"],
                 found == ["owns_agents"], repr(found))
        suite.ok("a profile reaching skills/ through a symlink is not "
                 "discovered as agents", "linked_skills" not in found,
                 repr(found))
        suite.ok("a skills/ with no AGENTS.md is not discovered as agents",
                 "skills_only" not in found, repr(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_symlinks(suite):
    root = tree()
    try:
        using(root)
        plant(root, "real", ["skills"])
        plant(root, "linked_profile", [], profile_link=os.path.join(
            root, "profiles", "real"))
        plant(root, "linked_claude", [], claude_link=os.path.join(
            root, "profiles", "real", ".claude"))
        plant(root, "linked_capability", [])
        os.symlink(os.path.join(root, "profiles", "real", ".claude", "skills"),
                   os.path.join(root, "profiles", "linked_capability",
                                ".claude", "skills"))
        found = profile_discovery.discover("skills")
        suite.ok("a symlinked profile directory is not discovered",
                 "linked_profile" not in found, repr(found))
        suite.ok("a symlinked .claude is not discovered",
                 "linked_claude" not in found, repr(found))
        suite.ok("a symlinked capability directory is not discovered",
                 "linked_capability" not in found, repr(found))
        suite.ok("the real profile beside them is discovered",
                 found == ["real"], repr(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_not_directories(suite):
    root = tree()
    try:
        using(root)
        plant(root, "real", ["hooks"])
        with open(os.path.join(root, "profiles", "loose.md"), "w") as handle:
            handle.write("not a profile\n")
        found = profile_discovery.discover("hooks")
        suite.ok("a file where a profile directory goes is not discovered",
                 found == ["real"], repr(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_empty(suite):
    root = tree()
    try:
        using(root)
        suite.ok("nothing under profiles/ discovers nothing",
                 profile_discovery.discover("skills") == [],
                 repr(profile_discovery.discover("skills")))
        suite.ok("nothing under profiles/ names nothing",
                 profile_discovery.names() == [],
                 repr(profile_discovery.names()))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_rejects(suite):
    root = tree()
    try:
        using(root)
        plant(root, "real", ["skills"])
        for bad in ("Skills", "settings", "", "skills/nested"):
            try:
                profile_discovery.discover(bad)
            except ValueError:
                suite.ok("an unknown capability %r raises" % bad, True)
            else:
                suite.ok("an unknown capability %r raises" % bad, False,
                         "it returned instead")
        try:
            profile_discovery.discover()
        except ValueError:
            suite.ok("no capability at all raises", True)
        else:
            suite.ok("no capability at all raises", False,
                     "it returned instead")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_names(suite):
    root = tree()
    try:
        using(root)
        plant(root, "owns_skills", ["skills"])
        plant(root, "owns_nothing", [])
        plant(root, "linked_profile", [], profile_link=os.path.join(
            root, "profiles", "owns_skills"))
        os.makedirs(os.path.join(root, "profiles", "__pycache__"), exist_ok=True)
        os.makedirs(os.path.join(root, "profiles", ".hidden"), exist_ok=True)
        with open(os.path.join(root, "profiles", "loose.md"), "w") as handle:
            handle.write("not a profile\n")
        found = profile_discovery.names()
        suite.ok("names() carries a profile owning no capability",
                 "owns_nothing" in found, repr(found))
        suite.ok("names() carries a symlinked profile directory",
                 "linked_profile" in found, repr(found))
        suite.ok("names() drops __pycache__", "__pycache__" not in found)
        suite.ok("names() drops a dotfile", ".hidden" not in found)
        suite.ok("names() drops a loose file", "loose.md" not in found)
        suite.ok("names() is sorted", found == sorted(found), repr(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)

def label_file(root, profile, body):
    base = os.path.join(root, "profiles", profile, ".claude", "scripts")
    os.makedirs(base, exist_ok=True)
    with open(os.path.join(base, "skill-env.sh"), "w") as handle:
        handle.write(body)


def raises(profile):
    try:
        profile_discovery.merge_claim_label(profile)
    except ValueError as error:
        return str(error)
    return ""


def check_label(suite):
    root = tree()
    try:
        using(root)
        label_file(root, "filled", '  "merge_claim_label": "merging" ,\n')
        label_file(root, "empty", '    "merge_claim_label": "",\n')
        label_file(root, "absent", '    "plan_folder": "x",\n')
        label_file(root, "twice", '  "merge_claim_label": "a",\n'
                                  '  "merge_claim_label": "b",\n')
        label_file(root, "computed", '  "merge_claim_label": $SOMETHING,\n')
        suite.ok("a non-empty label comes back stripped",
                 profile_discovery.merge_claim_label("filled") == "merging",
                 repr(profile_discovery.merge_claim_label("filled")))
        suite.ok("an empty label is the absent case, not an error",
                 profile_discovery.merge_claim_label("empty") == "")
        for profile, want in (("absent", "0 merge_claim_label"),
                              ("twice", "2 merge_claim_label"),
                              ("computed", "not a string literal"),
                              ("missing", "cannot read")):
            message = raises(profile)
            suite.ok("%s raises naming the cause" % profile, want in message,
                     repr(message))
            suite.ok("%s names the profile in the message" % profile,
                     message.startswith(profile + ":"), repr(message))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    using(REPO)
    answers = {}
    for profile in profile_discovery.discover("scripts"):
        message = raises(profile)
        suite.ok("%s declares one readable merge_claim_label" % profile,
                 message == "", message)
        if not message:
            answers[profile] = profile_discovery.merge_claim_label(profile)
    suite.ok("the real repo has a profile with no merge claim",
             "" in answers.values(), repr(answers))
    suite.ok("the real repo has a profile with a merge claim",
             any(answers.values()), repr(answers))


def check_unreadable(suite):
    root = tree()
    try:
        using(root)
        plant(root, "real", ["agents"])
        skills = os.path.join("profiles", "real", ".claude", "skills")
        suite.ok("a readable skills folder has no unreadable file",
                 profile_discovery.unreadable_skills("real") == {},
                 repr(profile_discovery.unreadable_skills("real")))
        gone = os.path.join(skills, "one", "gone.md")
        os.makedirs(os.path.join(root, skills, "one"))
        os.symlink("nowhere.md", os.path.join(root, gone))
        found = profile_discovery.unreadable_skills("real")
        suite.ok("a file that cannot be opened is named, and no other",
                 list(found) == [gone] and found[gone].startswith(gone + ": cannot read it ("),
                 repr(found))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def check_real_repo(suite):
    using(REPO)
    every = profile_discovery.names()
    suite.ok("the real repo has at least one profile", bool(every), repr(every))
    for capability in profile_discovery.CAPABILITIES:
        found = profile_discovery.discover(capability)
        suite.ok("every %s profile is a name" % capability,
                 set(found) <= set(every), repr(found))
        for profile in found:
            base = os.path.join(REPO, "profiles", profile, ".claude")
            suite.ok("%s really owns .claude/%s" % (profile, capability),
                     profile_discovery.owns(base, capability))
            suite.ok("%s/.claude is not a symlink" % profile,
                     not os.path.islink(base))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    original = profile_discovery.REPO
    suite = Suite()
    try:
        check_capability(suite)
        check_file_capability(suite)
        check_nested_file_capability(suite)
        check_symlinks(suite)
        check_not_directories(suite)
        check_empty(suite)
        check_rejects(suite)
        check_names(suite)
        check_label(suite)
        check_unreadable(suite)
        check_real_repo(suite)
    finally:
        profile_discovery.REPO = original

    if suite.failures:
        print("check-profile-discovery: %d of %d checks failed"
              % (suite.failures, suite.checked))
        return 1
    print("check-profile-discovery: %d checks passed" % suite.checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
