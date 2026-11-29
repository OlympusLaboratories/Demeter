#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

COMMIT_SITES = (
    ('autopilot', 'Step 2', re.compile(r'^## Step 2: Commit\s*$'), re.compile(r'^## ')),
    ('fix-linear', 'Step 6 item 1',
     re.compile(r'^1\. Invoke the `commit-msg` skill\b'), re.compile(r'^\d+\. ')),
    ('fix-freeform', '5a',
     re.compile(r'^### 5a\. Commit message\s*$'), re.compile(r'^### ')),
)

AGENT_SITE = ('autopilot', 'base-check section',
              re.compile(r'^### Account for what landed on the base\b'),
              re.compile(r'^### '))

FENCE = re.compile(r'^\s*(?:```|~~~)')

BANNED = (
    ('git add -A', re.compile(r'git add -A')),
    ('git add .', re.compile(r'git add \.')),
    ('git add -u', re.compile(r'git add -u')),
    ('git commit -a', re.compile(r'git commit -a')),
)

EXPLICIT = re.compile(r'git add -- ')
TIMING = re.compile(r'immediately before the commit', re.I)
AFTER = re.compile(r'after the commit', re.I)
STATUS = re.compile(r'status --porcelain')
ALL_UNTRACKED = re.compile(r'--untracked-files=all')
SWEEPS = re.compile(r'sitting in the tree', re.I)
OMITS = re.compile(r'silently drop', re.I)
REPORTED = re.compile(r'report[^.]{0,160}never[^.]{0,80}commit', re.I)
BLIND = re.compile(r'ignore rule', re.I)

NOTHING_UNDER = re.compile(r'nothing under the repositor', re.I)
MKTEMP = re.compile(r'mktemp -d')
WEAKER = re.compile(r'prompt is the weaker half', re.I)
BOTH_WROTE = re.compile(r'both wrote into the repositor', re.I)
ATTRIBUTABLE = re.compile(r'attributable', re.I)

RULES = """check-staging-rule.py -- the staging policy in the commit step of the three
skills that reach a commit, and the stray-write read at the one step that spawns
an agent against the working tree, in every discovered profile.

what it is written against

  a subagent writes into the worktree it was told to leave alone, and the next
  commit sweeps the file up. the prose control against the write was measured
  at 0 of 2: both base-check agents on one run were given an emphatic read-only
  clause naming the repository path, a scratch directory and an instruction to
  clean up -- the second warned by name about the first -- and both wrote into
  the repository anyway. both disclosed it and both cleaned up, so
  self-reporting is not the gap.

  what made that a commit risk rather than a mess was that NO SKILL PRESCRIBED
  A STAGING COMMAND AT ALL. measured before the fix: `git add -A` and
  `git add .` appeared in none of the three skills, autopilot Step 2 said only
  "commit with the message it produces", and commit-msg Step 1c opens "Get
  staged changes first". so the run invented the command, and the natural
  invention sweeps the tree.

  the hazard was already named once in autopilot with no rule attached -- the
  Step 10 stack-file paragraph records that an in-repo .claude/autopilot/ file
  "shows up as untracked in git status and a run that stages broadly can commit
  it". a documented hazard beside a live instance of itself.

why a separate checker at all

  check-transform.py compares each copy against its counterpart ACROSS
  profiles and never two skills against each other, so a staging rule deleted
  identically from all three profiles is not drift, and one missing from a
  sibling skill is invisible to every other check. the agreement of the three
  skills is the one property nothing else pins.

the unit is the SLICE, bounded at BOTH ends

  one start anchor per site, required to match EXACTLY ONCE, and a stop anchor
  that is the next structural sibling. structural rather than the next step's
  own wording, so a legitimate reword next door does not break the slice.

  an unterminated slice is an ERROR rather than a fallback to end-of-file. an
  assertion scoped to a slice is only as strong as the slice, and a slice that
  runs to the end of the file is a file search wearing a section's name.

  the fence mask is computed before BOTH anchor searches, not only before the
  terminator hunt. five sibling checkers built the start list one line earlier,
  unmasked, so a fenced example quoting a start anchor counted as a second
  anchor and refused a repository whose prose was entirely correct.

what the commit slice owes, in all three skills in every profile

  it names all four forbidden spellings -- `git add -A`, `git add .`,
  `git add -u` and `git commit -a`. without the exact spelling there is nothing
  for the next run to grep, which is the whole of how this survived.

  all four are named because THEY FAIL IN OPPOSITE DIRECTIONS and a reader
  refused one reaches for the other. measured in a planted repository holding a
  modified tracked file, a new file the run created and an agent's stray file:
  `git add -A` stages all three, and `git add -u` stages the modified file
  alone and silently drops the run's own new file. a rule that forbade only the
  sweeping pair would swap a loud defect for a silent one, so both the sweep
  and the omission are pinned.

  it gives the positive form, `git add -- <paths>`. the positive half is pinned
  BESIDE the prohibition because deleting a command satisfies a prohibition,
  and because a reader just refused a flag needs what to do more than what not
  to.

  it carries the TIMING as well as the paths -- immediately before the commit.
  an index staged earlier does not hold an edit made since, which is a sibling
  defect with its own ticket; a staging command with no timing is one a run
  issues early.

  it reads the tree AFTER the commit, with `status --porcelain` and
  `--untracked-files=all`, and says a left-over path is REPORTED rather than
  staged. that read is the half that works when the agent ignores its prompt,
  which is the measured case. the flag is pinned because it is what makes the
  read a report: measured, the default collapses a stray directory to its own
  name and `=all` names each file inside it, which is what matters when the
  question is whether an agent wrote a token into one.

  it states the blind spot -- a path an ignore rule hides is invisible to the
  read, and invisible to every staging command too, so it cannot reach a commit
  either. a limit written down is a limit nobody has to rediscover.

the absent half is the one that matters

  no fence body in any of the discovered files may carry a forbidden spelling.
  the prose must quote what it forbids, so a file-wide grep would fire on the
  prohibition itself -- the way a defence ends up forbidding the feature -- and
  a command is the one place the spelling may never appear.

  every occurrence must fall INSIDE the commit slice. the spelling is pinned in
  both directions, so a second mention elsewhere is indistinguishable to any
  checker from the regression. neither absent assertion can pass vacuously,
  since the present half requires the spelling to exist in the slice.

what the base-check slice owes, in autopilot in every profile

  it tells the agent it writes nothing under the repository and gives it a
  `mktemp -d` of its own. this step spawns the one agent in these three skills
  that reads the working tree, and before this change it said nothing about
  writing at all -- the clause the two violating agents broke was improvised by
  that run rather than prescribed here.

  it names the prompt as the WEAKER half and the read as the stronger one. that
  ordering is the opposite of how the two read on the page, and getting it
  backwards is how "repeat the prohibition more emphatically" becomes the fix
  -- which is the move that produced the second violation.

  it records that BOTH agents wrote into the repository. the 0-of-2 reading is
  the only thing that makes the sentence above an observation rather than a
  preference.

  it says reporting the path HERE is what makes it attributable. the commit
  step's read catches the same file three steps later, so the per-site read
  buys attribution rather than detection, and a reader who thinks it buys
  detection will delete it as redundant.

vacuity

  zero discovered profiles is an error, and so is zero slices checked. those
  are the states in which every assertion above passes while asserting
  nothing. the count and the names go in the ok line so a narrowed set is
  visible rather than inferred.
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
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        skill, 'SKILL.md')
    if not os.path.isfile(path):
        problems.append(f'{label}: no SKILL.md at {path}, but it is listed')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def slice_at(problems, label, site, lines, start_re, stop_re):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(
            f'{label}: {len(starts)} opener(s) matching {site}; expected 1. the rule '
            f'lives in that step, so a checker that cannot find the step asserts '
            f'nothing about where the rule is')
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


def check_commit_slice(problems, label, site, lines, start, stop, mask):
    text = normalise('\n'.join(lines[start:stop]))

    for name, pattern in BANNED:
        inside = 0
        for i, line in enumerate(lines):
            if not pattern.search(line):
                continue
            if mask[i]:
                problems.append(
                    f'{label}: line {i + 1} carries {name} inside a fenced block. the '
                    f'prose must quote the forbidden spelling, which is why the unit is '
                    f'the fence body: a command is the one place it may never appear')
            elif start <= i < stop:
                inside += 1
            else:
                problems.append(
                    f'{label}: line {i + 1} carries {name} outside the {site} slice, '
                    f'where there is no prohibition for it to belong to. the spelling is '
                    f'pinned in both directions, so a second mention elsewhere is '
                    f'indistinguishable from a regression')
        if not inside:
            problems.append(
                f'{label}: the {site} slice never names {name}, so the next run has '
                f'nothing to grep. a staging grep across the three skills returned '
                f'nothing at all before this rule existed, which is how the command '
                f'came to be invented at runtime')

    if not EXPLICIT.search(text):
        problems.append(
            f'{label}: the {site} slice gives no explicit-path staging form, so it '
            f'forbids four commands and never says what to run. deleting a command '
            f'satisfies a prohibition, which is why the positive half is pinned beside '
            f'it')
    if not TIMING.search(text):
        problems.append(
            f'{label}: the {site} slice does not say to stage immediately before the '
            f'commit. a staging command with no timing is one a run issues early, and '
            f'an index staged earlier does not hold an edit made since')
    if not SWEEPS.search(text):
        problems.append(
            f'{label}: the {site} slice does not say that a blanket stage commits '
            f'whatever is sitting in the tree, which is the mechanism rather than the '
            f'style objection')
    if not OMITS.search(text):
        problems.append(
            f'{label}: the {site} slice does not record that the tracked-only forms '
            f'silently drop a file the run created. a rule naming only the sweeping '
            f'pair sends the next reader to the omitting pair, swapping a loud defect '
            f'for a silent one')
    if not AFTER.search(text) or not STATUS.search(text):
        problems.append(
            f'{label}: the {site} slice does not read the tree with status --porcelain '
            f'after the commit. that read is the half that works when an agent ignores '
            f'its prompt, which is the measured case rather than the hypothetical one')
    elif not ALL_UNTRACKED.search(text):
        problems.append(
            f'{label}: the {site} slice reads the tree without --untracked-files=all, '
            f'which is what makes it a report: measured, the default collapses a stray '
            f'directory to its own name where the flag names each file inside it')
    if not REPORTED.search(text):
        problems.append(
            f'{label}: the {site} slice does not say a left-over path is reported '
            f'rather than folded into a commit. detecting the file and then staging it '
            f'is the original defect with one more step in front of it')
    if not BLIND.search(text):
        problems.append(
            f'{label}: the {site} slice does not state the read\'s blind spot, that a '
            f'path an ignore rule hides is invisible to it and to every staging command '
            f'alike. a limit written down is a limit nobody has to rediscover')


def check_agent_slice(problems, label, site, lines, start, stop):
    text = normalise('\n'.join(lines[start:stop]))

    if not NOTHING_UNDER.search(text):
        problems.append(
            f'{label}: the {site} slice does not tell the agent it writes nothing under '
            f'the repository. this is the one step in these skills that spawns an agent '
            f'against the working tree, and it said nothing about writing at all')
    if not MKTEMP.search(text):
        problems.append(
            f'{label}: the {site} slice gives the agent no mktemp -d of its own. a '
            f'prohibition leaving no way to do the work is what gets improvised around')
    if not ALL_UNTRACKED.search(text):
        problems.append(
            f'{label}: the {site} slice does not read the tree with '
            f'--untracked-files=all when the agent returns, which is the half that '
            f'works when the prompt is ignored')
    if not WEAKER.search(text):
        problems.append(
            f'{label}: the {site} slice does not name the prompt as the weaker half and '
            f'the read as the stronger one. that ordering is the opposite of how the '
            f'two read on the page, and getting it backwards is how repeating the '
            f'prohibition more emphatically becomes the fix')
    if not BOTH_WROTE.search(text):
        problems.append(
            f'{label}: the {site} slice does not record that both agents wrote into the '
            f'repository. the 0-of-2 reading is the only thing that makes the sentence '
            f'above an observation rather than a preference')
    if not ATTRIBUTABLE.search(text):
        problems.append(
            f'{label}: the {site} slice does not say that reporting the path here is '
            f'what makes it attributable. the commit step catches the same file three '
            f'steps later, so a reader who thinks this read buys detection deletes it '
            f'as redundant')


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
    commit_checked = 0
    agent_checked = 0

    for profile in profiles:
        for skill, site, start_re, stop_re in COMMIT_SITES:
            label = f'{profile}/{skill}'
            lines = read_skill(problems, label, profile, skill)
            if lines is None:
                continue
            found = slice_at(problems, label, site, lines, start_re, stop_re)
            if found is None:
                continue
            start, stop, mask = found
            commit_checked += 1
            check_commit_slice(problems, label, site, lines, start, stop, mask)

        skill, site, start_re, stop_re = AGENT_SITE
        label = f'{profile}/{skill}'
        lines = read_skill(problems, label, profile, skill)
        if lines is not None:
            found = slice_at(problems, label, site, lines, start_re, stop_re)
            if found is not None:
                start, stop, _ = found
                agent_checked += 1
                check_agent_slice(problems, label, site, lines, start, stop)

    if not commit_checked or not agent_checked:
        problems.append(
            f'{commit_checked} commit slice(s) and {agent_checked} base-check slice(s) '
            f'were checked; both must be non-zero or every assertion above passes while '
            f'asserting nothing')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {commit_checked} commit step(s) and {agent_checked} base-check '
          f'section(s) across {len(profiles)} discovered profile(s): '
          f'{", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
