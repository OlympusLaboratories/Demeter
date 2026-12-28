#!/usr/bin/env python3
"""Resolve the real profiles under profiles/ by the capability a checker needs."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CAPABILITIES = ('skills', 'hooks', 'scripts', 'instructions', 'agents')

FILES = {'instructions': 'CLAUDE.md', 'agents': os.path.join('skills', 'AGENTS.md')}

CLAIM_LABEL = re.compile(r'\s*"merge_claim_label"\s*:')

RULES = """profile_discovery.py - the one owner of "which profiles are real".

  discover(*capabilities) returns the sorted names of every real directory
  under profiles/ that ships its own .claude/<capability> for EVERY capability
  given, each one of skills, hooks, scripts, instructions or agents.

  instructions and agents are FILE capabilities - .claude/CLAUDE.md and
  .claude/skills/AGENTS.md - and the rest are directories. agents exists for
  check-agents-md-size.py, and its path runs through skills/, so every
  segment below .claude is link-checked: the pi profile reaches skills/
  through a symlink and must not count as owning that AGENTS.md. FILES holds that mapping and owns() dispatches on it, so a
  caller never spells the filename. it exists because
  check-swarm-opt-in-rule.py asserts about CLAUDE.md as well as about two
  SKILL.md files, and rostering it on skills alone dropped a profile that owns
  a real CLAUDE.md while reaching skills/ through a symlink - the rule below
  that the filter must name everything the checker drives, broken by the very
  conversion that introduced it. caught in review.

  names() returns every profile directory under profiles/, whatever it ships.
  That is the set no checker may write down, and it is what
  check-profile-literals.py greps for.

  merge_claim_label(profile) returns that profile's own merge_claim_label
  default, read out of its .claude/scripts/skill-env.sh, with the empty string
  meaning the forge serializes merges itself and this profile owes no
  merge-claim prose at all. It raises ValueError when the key is missing,
  declared twice, or not a string literal, so a caller appends the message to
  its own problems rather than dying: a key that cannot be read must not decide
  which half of a gated assertion runs.

  It lives here because three checkers need the same answer and
  check-profile-literals.py forbids all of them from writing a profile name
  down. check-serialized-merge-rule.py asserts that a labelled profile carries
  the merge-claim section and that an unlabelled one carries none,
  check-quota-gate-rule.py does the same for the release instruction in pause,
  and check-merge-queue.py does it for the queue page. Three copies of the
  parse is the drift the one-owner rule exists against, and the key is inside
  a file check-transform.py exempts, so nothing else compares it across
  profiles.

  unreadable_skills(profile) returns {path: problem} for every file and folder
  under that profile's .claude/skills that cannot be opened, and {} when there
  is none. a checker reports each problem and reads none of those files, so an
  unreadable file is a failed check that names it and not a traceback.

  `profile_discovery.py discover <capability>...` prints the same answer one
  name per line, which is how a SHELL checker reaches it. check-publish-artifact.sh
  carried its own inline copy of the guards and drifted the first time a guard
  was added here and not there - caught in review. A second copy held together
  by prose is a copy that drifts, so there is one copy and shell calls it.

what it is written against:

  eleven checkers under tests/ used to write the profile list down by hand. a
  fourth profile added under profiles/ was silently outside all of them: every
  path they assert about still existed, so they kept passing and simply stopped
  covering the new profile. that is the roster failure this repo has already
  fixed twice by replacing a hand-maintained list with discovery.

  it derives from CAPABILITY rather than from names, so the pi profile excludes
  itself without a denylist: it reaches skills, hooks and scripts through
  symlinks into the home profile, so it owns no copy for a checker to assert
  about. a denylist fails on a CORRECT repo the next time a profile legitimately
  ships one directory fewer, and a check that fires on correct runs is one
  people learn to read past.

  the capability is an argument rather than a single list everybody calls,
  because the discriminator belongs to what the checker asserts about. a
  checker driving the notification hook must not be skipped by a profile's
  missing skill directory, and vice versa.

  SEVERAL capabilities are accepted because a checker may drive more than one
  artefact. check-checklist-gate.py asserts about the Stop hook AND the writer
  script that shares the marker file with it, so discovering on hooks alone
  admitted a profile owning hooks without scripts and then died on a path that
  does not exist. the filter must name everything the checker drives.

  it deliberately does NOT key on the asserted file itself. every caller fails
  when a listed artefact is missing, and keying discovery on that same file
  would turn the failure into a silent skip - the roster defect arriving by the
  back door.

  EVERY segment is link-checked: the profile directory, the .claude directory
  inside it, and .claude/<capability>. os.path.isdir resolves through all
  three, which is how an earlier checker reported four profiles where the repo
  has three real copies - and the middle segment was uncovered until a review
  found it, so a profile laid out as a real directory holding one
  .claude symlink counted as owning real copies of everything.

why it is declared in run-all.sh HELPERS

  run-all.sh runs every tests/*.py as a checker. a module defining only
  functions would run, exit 0 and be counted as a checker asserting nothing -
  the one hole that file documents about itself and says nothing can infer. so
  a bare invocation of this file prints what it discovers and exits 1, naming
  itself a helper: forgetting the declaration is loud rather than silent.
  `rules` and `list` are the read-only forms and exit 0.

  check-profile-discovery.py is what pins the behaviour above. every checker
  that asserts about a profile trusts this file to answer which ones are real,
  and nothing asserted what it returned until that checker existed - so
  deleting a link guard left all of them green while the set they covered
  silently changed. the number of callers is deliberately not written down
  here: it is a hand-maintained count inside the file whose whole subject is
  that a hand-maintained roster goes stale, and it went stale the first time a
  checker was converted.
"""


def names():
    root = os.path.join(REPO, 'profiles')
    return sorted(name for name in os.listdir(root)
                  if not name.startswith('.')
                  and name != '__pycache__'
                  and os.path.isdir(os.path.join(root, name)))


def owns(base, capability):
    owned = base
    for part in FILES.get(capability, capability).split(os.sep):
        owned = os.path.join(owned, part)
        if os.path.islink(owned):
            return False
    if capability in FILES:
        return os.path.isfile(owned)
    return os.path.isdir(owned)


def discover(*capabilities):
    if not capabilities:
        raise ValueError('discover() needs at least one capability; expected '
                         'some of %s' % ', '.join(CAPABILITIES))
    for capability in capabilities:
        if capability not in CAPABILITIES:
            raise ValueError(
                'unknown capability %r; expected one of %s'
                % (capability, ', '.join(CAPABILITIES)))
    root = os.path.join(REPO, 'profiles')
    found = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if os.path.islink(path) or not os.path.isdir(path):
            continue
        base = os.path.join(path, '.claude')
        if os.path.islink(base) or not os.path.isdir(base):
            continue
        if all(owns(base, capability) for capability in capabilities):
            found.append(name)
    return found


def merge_claim_label(profile):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts',
                        'skill-env.sh')
    try:
        with open(path, encoding='utf-8') as handle:
            lines = handle.read().split('\n')
    except OSError as error:
        raise ValueError('%s: cannot read its skill-env.sh: %s'
                         % (profile, error))
    declared = [line for line in lines if CLAIM_LABEL.match(line)]
    if len(declared) != 1:
        raise ValueError('%s: %d merge_claim_label defaults; expected exactly 1. '
                         'this key is the seam the whole merge queue turns on, and '
                         'check-transform.py exempts this file, so nothing else '
                         'compares it across profiles' % (profile, len(declared)))
    found = re.search(r':\s*"([^"]*)"', declared[0])
    if found is None:
        raise ValueError('%s: merge_claim_label is not a string literal, so the '
                         'absent case cannot be expressed: %s'
                         % (profile, declared[0].strip()))
    return found.group(1).strip()


def unreadable_skills(profile):
    problems = {}

    def note(error):
        label = os.path.relpath(error.filename, REPO)
        problems[label] = '%s: cannot read it (%s)' % (label, error.strerror)

    for folder, _, files in os.walk(os.path.join(REPO, 'profiles', profile, '.claude', 'skills'),
                                    onerror=note):
        for name in files:
            try:
                open(os.path.join(folder, name), 'rb').close()
            except OSError as error:
                note(error)
    return problems


def vacuous(*capabilities):
    return ('no profile under profiles/ ships its own %s, so every assertion '
            'would pass vacuously'
            % ' and '.join('.claude/%s' % FILES.get(one, one)
                           for one in capabilities))


def report():
    for capability in CAPABILITIES:
        found = discover(capability)
        print('  %-8s %d: %s' % (capability, len(found),
                                 ', '.join(found) if found else '(none)'))
    every = names()
    print('  %-8s %d: %s' % ('names', len(every),
                             ', '.join(every) if every else '(none)'))
    for name in discover('scripts'):
        try:
            label = merge_claim_label(name)
        except ValueError as error:
            shown = 'unreadable: %s' % error
        else:
            shown = repr(label) if label else "'' (no merge claim here)"
        print('  %-8s %s: %s' % ('claim', name, shown))


def main(argv):
    if len(argv) > 1 and argv[1] == 'rules':
        print(RULES, end='')
        return 0
    if len(argv) > 1 and argv[1] == 'list':
        report()
        return 0
    if len(argv) > 2 and argv[1] == 'discover':
        try:
            found = discover(*argv[2:])
        except ValueError as error:
            print('profile_discovery.py: %s' % error, file=sys.stderr)
            return 2
        for name in found:
            print(name)
        return 0
    print('profile_discovery.py is a helper, not a checker. it discovers:')
    report()
    print()
    print('declare it in run-all.sh HELPERS, or call it as '
          '`profile_discovery.py list`.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
