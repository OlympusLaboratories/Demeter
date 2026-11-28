#!/usr/bin/env python3
"""Resolve the real profiles under profiles/ by the capability a checker needs."""

import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CAPABILITIES = ('skills', 'hooks', 'scripts')

RULES = """profile_discovery.py - the one owner of "which profiles are real".

  discover(capability) returns the sorted names of every real directory under
  profiles/ that ships its own .claude/<capability>, where capability is one of
  skills, hooks or scripts.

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

  it deliberately does NOT key on the asserted file itself. every caller fails
  when a listed artefact is missing, and keying discovery on that same file
  would turn the failure into a silent skip - the roster defect arriving by the
  back door.

  a symlinked profile directory is skipped, and so is a symlinked capability
  directory. os.path.isdir resolves through both, which is how an earlier
  checker reported four profiles where the repo has three real copies.

why it is declared in run-all.sh HELPERS

  run-all.sh runs every tests/*.py as a checker. a module defining only
  functions would run, exit 0 and be counted as a checker asserting nothing -
  the one hole that file documents about itself and says nothing can infer. so
  a bare invocation of this file prints what it discovers and exits 1, naming
  itself a helper: forgetting the declaration is loud rather than silent.
  `rules` and `list` are the read-only forms and exit 0.
"""


def discover(capability):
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
        owned = os.path.join(path, '.claude', capability)
        if os.path.islink(owned) or not os.path.isdir(owned):
            continue
        found.append(name)
    return found


def vacuous(capability):
    return ('no profile under profiles/ ships its own .claude/%s, so every '
            'assertion would pass vacuously' % capability)


def report():
    for capability in CAPABILITIES:
        found = discover(capability)
        print('  %-8s %d: %s' % (capability, len(found),
                                 ', '.join(found) if found else '(none)'))


def main(argv):
    if len(argv) > 1 and argv[1] == 'rules':
        print(RULES, end='')
        return 0
    if len(argv) > 1 and argv[1] == 'list':
        report()
        return 0
    print('profile_discovery.py is a helper, not a checker. it discovers:')
    report()
    print()
    print('declare it in run-all.sh HELPERS, or call it as '
          '`profile_discovery.py list`.')
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
