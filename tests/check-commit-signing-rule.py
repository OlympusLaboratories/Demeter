#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILLS = (
    ('autopilot/commit.md', 'Step 2', re.compile(r'^## Step 2: Commit\s*$'), re.compile(r'^## ')),
    ('fix-linear/deliver.md', 'Step 6 item 1',
     re.compile(r'^1\. Invoke the `commit-msg` skill\b'), re.compile(r'^\d+\. ')),
    ('fix-freeform/deliver.md', '5a',
     re.compile(r'^### 5a\. Commit message\s*$'), re.compile(r'^### ')),
)

FENCE = re.compile(r'^\s*(?:```|~~~)')

BANNED = (
    ('commit.gpgsign=false', re.compile(r'commit\.gpgsign\s*=\s*false')),
    ('--no-gpg-sign', re.compile(r'--no-gpg-sign')),
)

OWN_CONFIG = re.compile(r"repository.{0,3}s own configuration", re.I)
REAUTH = re.compile(r're-auth gate', re.I)
GPG_ERROR = re.compile(r'cannot run gpg', re.I)
RED_HERRING = re.compile(r'red herring', re.I)
SSH_FORMAT = re.compile(r'gpg\.format\s*=\s*ssh', re.I)
NO_ERROR = re.compile(r'commit prints no error', re.I)
NOT_UNSIGNED = re.compile(r'could not verify\b[^.]{0,40}unsigned', re.I)
VERIFY_FORMAT = (re.compile(r'%G\?'), re.compile(r'%GS'))

RULES = """check-commit-signing-rule.py -- the commit-signing prohibition in the three
skills that reach a commit, in every discovered profile.

what it is written against

  during one run the commit was issued as `git -c commit.gpgsign=false commit`,
  twice, with nothing asking for it. autopilot Step 2 said only "commit with
  the message it produces", and no skill mentioned signing anywhere near a
  commit -- so there was no rule to break and no checker to fail, and the flag
  was invented at runtime. signing was working on that machine, so the two
  unsigned commits bought nothing at all.

  the prohibition now lives in the commit step of autopilot, fix-linear and
  fix-freeform. this file pins it there. autopilot keeps that step in commit.md
  and each fix skill in deliver.md, beside its SKILL.md, so the flag is refused
  in every other .md file of each skill's folder too.

why a separate checker at all

  check-transform.py compares each copy against its counterpart ACROSS
  profiles and never two skills against each other, so a prohibition deleted
  identically from all three profiles is not drift, and one missing from a
  sibling skill is invisible to every other check. that is the same hole
  already recorded for a bullet present in one fix skill and absent from the
  other. the agreement of the three skills is the one property nothing else
  pins.

the unit is the SLICE, bounded at BOTH ends

  one start anchor per skill, required to match EXACTLY ONCE, and a stop anchor
  that is the next structural sibling -- the next `## ` heading, the next
  numbered item, the next `### ` heading. the stop is structural rather than
  the sibling step's own wording, because a slice terminated on content this
  checker does not independently require is a slice that breaks when somebody
  legitimately rewords the step after it.

  an unterminated slice is an ERROR rather than a fallback to end-of-file. an
  assertion scoped to a slice is only as strong as the slice, and a slice that
  runs to the end of the file is a file search wearing a section's name. that
  rule cost check-worktree-home-rule.py two drafts.

the fence mask is computed before BOTH anchor searches

  not only before the terminator hunt. five sibling checkers compute the mask
  and consult it when hunting the TERMINATOR while building the START list one
  line earlier, unmasked -- so a fenced example quoting a start anchor counts
  as a second anchor and the checker refuses a repository whose prose is
  entirely correct. measured in three of them, with a fourth as the control.
  this file masks both, and the durable fix is one shared slice_at in a helper
  module, which is a larger change than this one.

what the commit slice owes, in all three skills in every profile

  it names `commit.gpgsign=false`. without the exact spelling there is nothing
  for the next run to grep, which is the whole of how this defect survived:
  a grep for signing across profiles/ and tests/ returned a security-audit
  report placeholder and nothing else.

  it names `--no-gpg-sign` as well. a reader forbidden the `-c` form reaches
  for the flag that does the same thing and reads the prohibition as not about
  them -- the same over-correction the sibling checker pins with the positional
  argument.

  it says to commit under the REPOSITORY'S OWN CONFIGURATION. the prohibition
  alone says what not to do and never what to do, and a reader who has just
  been refused a flag needs the positive instruction more than the negative
  one.

  it routes a signing failure to The re-auth gate. this is the half that stops
  the next run switching signing off FOR A CAUSE: a failure to sign is a
  credential this session cannot supply, so it is named and asked about, never
  worked around. committing unsigned instead is the exact banned move that
  gate exists against -- switching a check off and reporting the work as done.

  it names the `cannot run gpg` error AS A RED HERRING, and names
  `gpg.format=ssh` as what makes it one. the run that invented the flag read
  that error twice and concluded first that signing was broken and then that
  gpg needed installing; both were wrong. without the second half a reader
  cannot tell whether the sentence is about their machine at all.

  it records that a genuinely UNSIGNED commit prints NO error. this is the
  measurement that kills the obvious wrong inference -- a reader with an
  unsigned commit and an error in front of them otherwise concludes the error
  means unsigned. measured in a throwaway repo under the same global config:
  --no-gpg-sign gives `N` and no error, while a good ssh signature verifies
  with no error either.

  it records that `N` beside that error means COULD NOT VERIFY rather than
  UNSIGNED, in that order. the ticket reporting this defect said the error
  "prints against every unsigned commit", and that is false: the message is
  git failing to verify a commit carrying a PGP signature with no gpg
  installed, which is every commit on a default branch whose merges the forge
  authored and signed with its own key -- confirmed by reading a `gpgsig
  -----BEGIN PGP SIGNATURE-----` header out of the landed commit. the
  assertion is DIRECTIONAL, so the mirror-image statement fails rather than
  passing on the same two words.

  it gives the one command that answers the question, `%G?` and `%GS` on a
  fresh commit. a prohibition that leaves no way to establish the fact leaves
  the reader exactly where the missing rule left them, which is the defect one
  step along.

what it pins ABSENT, and why the unit matters

  no FENCE BODY in any of the nine files may carry either banned spelling. the
  unit is the fence body rather than the file, because the prose necessarily
  quotes the shape it forbids -- a file-wide grep fires on the prohibition
  itself, which is how a defence ends up forbidding the feature instead of the
  regression.

  every occurrence of either spelling must fall INSIDE the commit slice.
  outside it there is no prohibition for it to belong to, so an occurrence
  there is either a recipe or a second rule, and neither is wanted. this is
  the prohibition pinned in both directions, and it is why the rule is
  deliberately NOT also added to either fix skill's Important Rules: a second
  mention there is indistinguishable, to any checker, from the regression.

  neither absent-half assertion can pass vacuously, which is the property that
  makes them worth having. the present half requires the spelling to exist in
  the slice, so deleting every mention from a file fails before the absence is
  ever reached.

what it deliberately does not check

  whether any run actually obeyed it. nothing reachable from a test observes a
  commit being made, so this pins what the prose instructs -- the same reason
  the re-auth gate shipped with no Stop interlock, and the same line
  check-stdin-body-rule.py and check-worktree-home-rule.py draw.

  the machine's signing configuration. that is per-machine and belongs to
  skill-env.sh's seam rather than to a checker, and a test asserting
  `commit.gpgsign` is true would fail on a correct machine that signs by some
  other means.

prose claims match over WHITESPACE-NORMALISED text

  the paragraphs are long and legitimately reflowable, and a one-line pin
  returns zero matches on text saying exactly the right thing across two
  lines. the fence and confinement checks keep line indices, because a fence is
  a property of a line.

the profile list is derived, not written down

  profile_discovery.discover('skills') answers it: a real directory under
  profiles/ shipping its own .claude/skills, which is the capability this file
  asserts about. zero discovered profiles is an error, that being the one
  state in which every assertion above passes vacuously, and the discovered
  count and names go in the ok line so a narrowed set is visible rather than
  inferred.
"""


def normalise(text):
    return re.sub(r'\s+', ' ', text)


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            mask[i] = True
            inside = not inside
            continue
        mask[i] = inside
    return mask


def read_skill(problems, label, profile, skill):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}, but it is listed')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def commit_slice(problems, label, site, lines, start_re, stop_re):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(
            f'{label}: {len(starts)} commit step opener(s) matching {site}; expected 1. '
            f'the prohibition lives in the commit step, so a checker that cannot find '
            f'that step asserts nothing about where it is')
        return None
    start = starts[0]
    stop = next((i for i in range(start + 1, len(lines))
                 if not mask[i] and stop_re.match(lines[i])), None)
    if stop is None:
        problems.append(
            f'{label}: the {site} slice has no structural sibling after it, so its span '
            f'has no far end. an assertion scoped to a slice is only as strong as the '
            f'slice, and an unterminated slice runs to the end of the file')
        return None
    return start, stop, mask


def sweep_rest(problems, profile, skill):
    folder, own = os.path.split(os.path.join(REPO, 'profiles', profile, '.claude',
                                             'skills', skill))
    names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
    for name in names:
        if name == own or not name.endswith('.md'):
            continue
        label = f'{profile}/{os.path.dirname(skill)}/{name}'
        try:
            with open(os.path.join(folder, name), encoding='utf-8') as handle:
                lines = handle.read().split('\n')
        except (OSError, UnicodeDecodeError) as error:
            problems.append(f'{label}: cannot read it: {error}')
            continue
        for i, line in enumerate(lines):
            for spelling, pattern in BANNED:
                if pattern.search(line):
                    problems.append(
                        f'{label}: line {i + 1} carries {spelling}, and the rule '
                        f'against it lives in {own}. a step in this file that runs the '
                        f'command is the regression the rule exists for')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  %s' % vacuous('skills'))
        return 1

    problems = []
    checked = 0

    for profile in profiles:
        for skill, site, start_re, stop_re in SKILLS:
            label = f'{profile}/{skill}'
            sweep_rest(problems, profile, skill)
            lines = read_skill(problems, label, profile, skill)
            if lines is None:
                continue
            found = commit_slice(problems, label, site, lines, start_re, stop_re)
            if found is None:
                continue
            start, stop, mask = found
            checked += 1
            text = normalise('\n'.join(lines[start:stop]))

            for name, pattern in BANNED:
                inside = 0
                for i, line in enumerate(lines):
                    if not pattern.search(line):
                        continue
                    if mask[i]:
                        problems.append(
                            f'{label}: line {i + 1} carries {name} inside a fenced '
                            f'block. the prose must quote the forbidden spelling, which '
                            f'is why the unit is the fence body: a command is the one '
                            f'place it may never appear')
                    elif start <= i < stop:
                        inside += 1
                    else:
                        problems.append(
                            f'{label}: line {i + 1} carries {name} outside the {site} '
                            f'slice, where there is no prohibition for it to belong to. '
                            f'the spelling is pinned in both directions, so a second '
                            f'mention elsewhere is indistinguishable from a regression')
                if not inside:
                    problems.append(
                        f'{label}: the {site} slice never names {name}, so the next run '
                        f'has nothing to grep. that is how this defect survived: a '
                        f'signing grep across profiles/ and tests/ returned a '
                        f'security-audit report placeholder and nothing else')

            if not OWN_CONFIG.search(text):
                problems.append(
                    f"{label}: the {site} slice does not say to commit under the "
                    f"repository's own configuration, so it refuses a flag and never "
                    f"says what to do instead")
            if not REAUTH.search(text):
                problems.append(
                    f'{label}: the {site} slice does not route a signing failure to The '
                    f're-auth gate, which is the half that stops the next run switching '
                    f'signing off for a cause rather than on a whim')
            if not GPG_ERROR.search(text) or not RED_HERRING.search(text):
                problems.append(
                    f'{label}: the {site} slice does not name the "cannot run gpg" error '
                    f'as a red herring. the run that invented the flag read that error '
                    f'twice and concluded first that signing was broken and then that '
                    f'gpg needed installing; both were wrong')
            elif not SSH_FORMAT.search(text):
                problems.append(
                    f'{label}: the {site} slice calls the error a red herring without '
                    f'naming gpg.format=ssh, which is what makes it one, so a reader '
                    f'cannot tell whether the sentence is about their machine')
            if not NO_ERROR.search(text):
                problems.append(
                    f'{label}: the {site} slice does not record that a genuinely '
                    f'unsigned commit prints no error, so a reader holding an unsigned '
                    f'commit and that error concludes the error means unsigned')
            if not NOT_UNSIGNED.search(text):
                problems.append(
                    f'{label}: the {site} slice does not say that N beside that error '
                    f'means could not verify RATHER THAN unsigned, in that order. the '
                    f'ticket reporting this had the mechanism backwards, and the '
                    f'mirror-image statement carries the same two words')
            for pattern in VERIFY_FORMAT:
                if not pattern.search(text):
                    problems.append(
                        f'{label}: the {site} slice does not give the command that '
                        f'settles whether signing works, so the prohibition leaves the '
                        f'reader where the missing rule left them')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} commit step(s) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}, {len(SKILLS)} skill(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
