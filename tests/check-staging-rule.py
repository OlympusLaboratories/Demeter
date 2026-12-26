#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

COMMIT_SITES = (
    ('autopilot/commit.md', 'Step 2', re.compile(r'^## Step 2: Commit\s*$'), re.compile(r'^## ')),
    ('fix-linear/deliver.md', 'Step 6 item 1',
     re.compile(r'^1\. Invoke the `commit-msg` skill\b'), re.compile(r'^\d+\. ')),
    ('fix-freeform/deliver.md', '5a',
     re.compile(r'^### 5a\. Commit message\s*$'), re.compile(r'^### ')),
)

AGENT_SITE = ('autopilot/merge.md', 'base-check section',
              re.compile(r'^### Account for what landed on the base\b'),
              re.compile(r'^### '))

FENCE = re.compile(r'^\s*(?:```|~~~)')

BANNED = (
    ('git add -A', re.compile(r'git add (?:-A|--all)\b')),
    ('git add .', re.compile(r'git add \.')),
    ('git add -u', re.compile(r'git add (?:-u|--update)\b')),
    ('git commit -a', re.compile(r'git commit (?:-a\b|--all\b)')),
    ('a blanket pathspec after --', re.compile(r'git add\s+--\s+(?:\.|:/)(?![\w/])')),
)

EXPLICIT = re.compile(r'git add -- ')
TIMING = re.compile(r'immediately before the commit', re.I)
AFTER = re.compile(r'after the commit', re.I)
STATUS = re.compile(r'status --porcelain')
ALL_UNTRACKED = re.compile(r'--untracked-files=all')
SWEEPS = re.compile(r'sitting in the tree', re.I)
OMITS = re.compile(r'silently drop', re.I)
REPORTED = re.compile(r'never[^.]{0,30}fold[^.]{0,30}into a commit', re.I)
BLIND = re.compile(r'ignore rule[^.]{0,120}invisible', re.I)
CONTENT_LIMIT = re.compile(r"run's own paths", re.I)
REFRESH = re.compile(r'git update-index --remove --again\b')
REVERSED = re.compile(r'update-index\s+--again\s+--remove\b')
OWNED = re.compile(r'git show --name-only --format= HEAD')
STOP = re.compile(r'both lists[^.]{0,60}`\?\?`[^.]{0,40}(?<!never )(?<!not )stops the run '
                  r'before the push', re.I)
PUSHED = re.compile(r'git branch -r --contains HEAD')
NEVER_AMEND = re.compile(r'pushed commit is never amended', re.I)
NOT_STATUS = re.compile(r'never[^.]{0,30}from[^.]{0,10}git status', re.I)
UNREGISTERED = re.compile(r'forgotten registration[^.]{0,40}like a stray', re.I)
SUBDIR = re.compile(r'only the paths under the working directory', re.I)

CHECKPOINT_SITE = ('autopilot/open.md', 'flag checkpoint',
                   re.compile(r'^### The flag checkpoint\b'),
                   re.compile(r'^### '))
BRANCH_PATHS = re.compile(r'git diff --name-only \S*\.\.\.HEAD')
BACK_TO_COMMIT = re.compile(r'back to Step 2', re.I)
UNPUSHED_ONLY = re.compile(r'on a branch with no pushed commits of its own', re.I)

COMMIT_MSG_SITE = ('commit-msg/SKILL.md', 'Step 1c',
                   re.compile(r'^### 1c\. Get the diff\s*$'),
                   re.compile(r'^### '))
STAGED_IS_CHANGE = re.compile(r'the staged diff is the change', re.I)
NO_CHANGES = re.compile(r'Stage the paths you want described with `git add -- <paths>` first\.')
OLD_NO_CHANGES = re.compile(r'Stage your changes with `git add` first')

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

  each of these skills keeps its steps in their own files, so autopilot's
  commit slice is in commit.md, its flag checkpoint in open.md and its base
  check in merge.md, and the commit slice of each fix skill is in deliver.md.
  the forbidden spellings are refused in every other .md file of each skill's
  folder too, or a step in a file nobody reads could bring one back.

  the fence mask is computed before BOTH anchor searches, not only before the
  terminator hunt. five sibling checkers built the start list one line earlier,
  unmasked, so a fenced example quoting a start anchor counted as a second
  anchor and refused a repository whose prose was entirely correct.

the unit for a COMMAND assertion is the FENCE BODY, not the slice

  a review panel found three of this file's first-draft assertions satisfied by
  the prose that explains the thing rather than by the command that does it.
  the sharpest: `--untracked-files=all` occurs twice in every commit slice, in
  the fenced recipe and in the sentence saying why the flag is there, so
  dropping it from the recipe in all nine copies left the checker green -- the
  one regression that assertion names could not fail it.

  so `fence_text` returns the fenced bodies inside a slice and nothing else,
  and every assertion about a command is scoped to it: the explicit-path form,
  `status --porcelain`, and the flag. the prose assertions stay on the whole
  slice, because prose is what they are about. this is the proxy-pinning
  failure one level up from the one the fence MASK already prevents.

what the commit slice owes, in all three skills in every profile

  it names all four forbidden spellings -- `git add -A`, `git add .`,
  `git add -u` and `git commit -a`. without the exact spelling there is nothing
  for the next run to grep, which is the whole of how this survived.

  each of those entries matches its LONG FORM too. measured in a planted repo:
  `git add --all` stages what `-A` stages, `git add --update` what `-u` does,
  and `git commit --all` what `commit -a` does -- so a roster of short flags
  alone permitted all three in a fence body, which is the one place the rules
  below say a forbidden spelling may never appear. one entry per SEMANTIC form
  rather than per spelling: the prose names the short form and stays readable,
  and the fence prohibition covers both.

  a BLANKET PATHSPEC AFTER `--` is forbidden as a fifth shape, and it is the
  one that was hiding inside the prescribed form. `git add -- .` matches the
  positive-form pattern and none of the four spellings above, because the `-- `
  separator defeats `git add \\.`; in a planted repo it staged every stray
  agent file, exactly as `git add -A` does. so the one assertion pinning the
  positive form endorsed the sweep the rule exists against. `git add -- :/` is
  the same evasion and is covered by the same entry.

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
  an index staged earlier does not hold an edit made since, which is how a
  fact-check correction was left unstaged and surfaced only because a later
  base merge refused the dirty tree; a staging command with no timing is one a
  run issues early.

  it reads the tree AFTER the commit, with `status --porcelain` and
  `--untracked-files=all` in the FENCE, and says a left-over path outside the
  commit is REPORTED rather than staged. that read is the half that works when
  the agent ignores its prompt, which is the measured case. the flag is pinned
  because it is what makes the read a report: measured, the default collapses a
  stray directory to its own name and `=all` names each file inside it, which
  is what matters when the question is whether an agent wrote a token into one.

  it says the explicit-path form stages the run's own PATHS rather than its own
  WORK, and that distinction is a measurement rather than pedantry: an agent
  line appended to a file this run also changed is staged along with the run's
  own edit to it, and the post-commit read then prints nothing. so NEITHER half
  of this control sees a stray write that lands inside a path already on the
  list. the mechanism cannot be extended to cover it -- the honest wording is
  what stands in for that -- which is why the claim is asserted rather than
  left to a reader to notice.

  it states ALL THREE blind spots. a path an ignore rule hides is invisible to
  the read and to every staging command alike, so it cannot reach a commit
  either; a stray write inside a run-changed path is invisible in the other
  direction, staged with that path and reported by nothing; and a forgotten
  registration reads like a stray, reported rather than committed. a limit
  written down is a limit nobody has to rediscover.

where the path list comes from, and what stops the run

  the explicit-path form named no SOURCE for its paths. a run's memory of its
  edits does not survive a compacted context, and `git status` names an
  agent's stray file too, so a list built from it stages the stray by name
  while reading as compliance. the slice therefore says the paths come from
  the implementer's report and the run's own edits, NEVER from `git status`,
  pinned in that order so "take them from git status" cannot pass.

  the index is the record. the run registers its paths with `git add -- `
  when the implementation ends and registers any later edit in the same turn,
  and `git update-index --remove --again` in the FENCE refreshes every
  registered path's content immediately before the commit. measured on git
  2.54.0 in a planted repository: the refresh picked up an edit made after
  staging, dropped a registered file deleted since, and touched neither a dirty
  unregistered file nor an untracked stray. the FLAG ORDER is pinned and the
  reverse order is forbidden in every fence: `--again --remove` refreshed
  nothing and exited 0, and `--again` alone aborted on the deleted file, so the
  commit went in with the stale content either way. the right order run from a
  subdirectory also refreshed nothing and exited 0, because `--again` covers
  only the paths under the working directory, so the slice says so and that
  wording is pinned.

  the post-commit read gained a second fenced command, `git show --name-only
  --format= HEAD`, and the slice says a path in both lists STOPS THE RUN
  BEFORE THE PUSH. that intersection is the exact shape of the defect -- a path
  the commit carries with content the commit left behind -- and an untracked
  stray can never be in it, so the stop cannot fold one into a commit. the pin
  requires `both lists` and the `??` exclusion in the SAME sentence as the
  phrase, so "any dirty path stops the run before the push" fails: without the
  intersection the stop fires on the user's own dirty files. it still refuses
  `never stops` and `not stops` directly before the phrase, the mirror-image
  wording.

  the remedy asks before it amends. `git branch -r --contains HEAD` in the
  FENCE says whether the commit is on a remote, and the slice says a pushed
  commit is never amended, so a dirty path found after a push gets a
  follow-up commit rather than rewritten history.

what the flag-checkpoint slice owes, in autopilot in every profile

  Step 3 can write a description after the Step 2 commit, so a fact-check fix
  made there is in no commit at all. the checkpoint before the push reads the
  tree with `status --porcelain` and `--untracked-files=all` in a fence,
  diffs every path the branch commits with a three-dot `...HEAD` in a fence,
  and sends a path in both back to Step 2. it is the one point every route
  crosses after the last fact-check and before anything external exists.

  the three-dot diff names every path the branch commits, which is exactly the
  unpushed commits' paths only on a branch with no pushed commits of its own.
  a feature branch that is already pushed lists its pushed commits' paths too,
  so that qualifier is pinned rather than left for a reader to infer.

what the commit-msg slice owes, in every profile

  `commit-msg` Step 1c reads the staged diff first, which is why a run staged
  before generating the message. the slice says the staged diff is the change,
  so a caller that registered its paths by name is told that is enough, and
  its no-changes message names `git add -- <paths>`. the old message, "Stage
  your changes with `git add` first", invited the early blanket add, so it may
  not appear anywhere in the file.

the two prose claims are pinned DIRECTIONALLY, not by their tokens

  the same panel found both of them satisfied by their own mirror images.
  `report … never … commit` matched "never leave it OUT of the commit" --
  prose instructing the exact thing the rule forbids -- so the pin is now on
  `never … fold … into a commit`. and a bare `ignore rule` matched "a path an
  ignore rule hides is swept in by every staging command", which is false and
  would send a run hunting for ignored files it cannot stage; the pin now
  requires `invisible` after it. this is the sibling signing checker's own
  recorded lesson -- pin the claim IN ORDER so the mirror-image statement fails
  rather than passing on the same two words -- which this file did not apply
  until it was caught not applying it.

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

  its fenced read runs `status --porcelain` as well as carrying the flag. the
  first draft asserted the flag alone, so `echo --untracked-files=all`
  satisfied it and the step the whole block is named for -- the half this file
  calls the stronger one -- need not have read the tree at all.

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


def fence_text(lines, start, stop, mask):
    """The bodies of the fenced blocks inside the slice, and nothing else.

    The commands are what a run executes, so an assertion about a command has
    to be scoped to them. Over the whole slice the prose that EXPLAINS a flag
    satisfies the assertion that the flag is in the recipe, which is the
    proxy-pinning failure this repository keeps rediscovering.
    """
    body = [lines[i] for i in range(start, stop)
            if mask[i] and not FENCE.match(lines[i])]
    return normalise('\n'.join(body))


def read_skill(problems, label, profile, skill):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}, but it is listed')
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
    fences = fence_text(lines, start, stop, mask)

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

    if not EXPLICIT.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice gives the explicit-path '
            f'staging form, so the slice forbids five shapes and never shows one to '
            f'run. deleting a command satisfies a prohibition, which is why the '
            f'positive half is pinned beside it — and pinned in the FENCE, since prose '
            f'quoting the form is not a recipe')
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
    if not AFTER.search(text):
        problems.append(
            f'{label}: the {site} slice does not say to read the tree after the commit. '
            f'that read is the half that works when an agent ignores its prompt, which '
            f'is the measured case rather than the hypothetical one')
    if not STATUS.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice runs status --porcelain, '
            f'so the step describes a tree read it does not prescribe')
    elif not ALL_UNTRACKED.search(fences):
        problems.append(
            f'{label}: the fenced tree read in the {site} slice omits '
            f'--untracked-files=all, which is what makes it a report: measured, the '
            f'default collapses a stray directory to its own name where the flag names '
            f'each file inside it. the flag is pinned in the FENCE because the slice '
            f'prose also explains it, and an assertion satisfied by the explanation '
            f'cannot fail the one regression it names')
    if not REPORTED.search(text):
        problems.append(
            f'{label}: the {site} slice does not say a left-over path is never FOLDED '
            f'INTO a commit. detecting the file and then staging it is the original '
            f'defect with one more step in front of it, and the claim is pinned '
            f'directionally because "never leave it out of the commit" is the '
            f'mirror-image instruction and carries the same words')
    if not BLIND.search(text):
        problems.append(
            f'{label}: the {site} slice does not state the read\'s blind spot, that a '
            f'path an ignore rule hides is INVISIBLE to it and to every staging command '
            f'alike. the direction is pinned because the mirror-image statement — that '
            f'such a path is swept in anyway — carries the same two words and is false')
    if not CONTENT_LIMIT.search(text):
        problems.append(
            f'{label}: the {site} slice claims the explicit-path form stages the run\'s '
            f'own WORK rather than its own PATHS. measured: an agent line appended to a '
            f'file the run changed is staged by `git add -- <that path>` and reported by '
            f'nothing afterwards, so the control bounds stray paths and not stray '
            f'content. the honest wording is the only thing standing in for a mechanism '
            f'that cannot see this')

    for i, line in enumerate(lines):
        if mask[i] and REVERSED.search(line):
            problems.append(
                f'{label}: line {i + 1} runs update-index with --again before --remove. '
                f'measured, that order refreshed nothing and exited 0, so the commit '
                f'went in with the stale content the refresh exists to replace')
    if not REFRESH.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice runs `git update-index '
            f'--remove --again`, so nothing refreshes the registered paths before the '
            f'commit and an edit made after staging is left out of it')
    if not SUBDIR.search(text):
        problems.append(
            f'{label}: the {site} slice does not say the refresh covers only the paths '
            f'under the working directory. measured, run from a subdirectory it '
            f'refreshed nothing and exited 0, the same silent failure as the reversed '
            f'flag order')
    if not NOT_STATUS.search(text):
        problems.append(
            f'{label}: the {site} slice does not say the path list never comes from '
            f'git status. that read names an agent\'s stray file too, so a list built '
            f'from it stages the stray by name while reading as compliance')
    if not OWNED.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice reads the paths the commit '
            f'touched with `git show --name-only --format= HEAD`, so the stop has no '
            f'set to intersect the tree read with')
    if not STOP.search(text):
        problems.append(
            f'{label}: the {site} slice does not say, in one sentence, that a path in both '
            f'lists with any status but `??` stops the run before the push. a stop without '
            f'the intersection fires on the user\'s own dirty files, and one without the '
            f'`??` exclusion invites folding a stray into the commit')
    if not PUSHED.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice asks whether the commit is on '
            f'a remote with `git branch -r --contains HEAD`, so the remedy amends without '
            f'knowing whether the commit is already pushed')
    if not NEVER_AMEND.search(text):
        problems.append(
            f'{label}: the {site} slice does not say a pushed commit is never amended, so '
            f'the remedy for a dirty path can rewrite history the remote already holds')
    if not UNREGISTERED.search(text):
        problems.append(
            f'{label}: the {site} slice does not state that a forgotten registration '
            f'reads like a stray, which is the limit of taking the path list from the '
            f'index')


def check_checkpoint_slice(problems, label, site, lines, start, stop, mask):
    text = normalise('\n'.join(lines[start:stop]))
    fences = fence_text(lines, start, stop, mask)

    if not STATUS.search(fences) or not ALL_UNTRACKED.search(fences):
        problems.append(
            f'{label}: the {site} slice has no fenced `status --porcelain '
            f'--untracked-files=all`, so the checkpoint before the push never reads '
            f'the tree a Step 3 fact-check may have edited')
    if not BRANCH_PATHS.search(fences):
        problems.append(
            f'{label}: the {site} slice has no fenced three-dot `git diff --name-only '
            f'...HEAD`, so the checkpoint has no set of committed paths to intersect '
            f'the tree read with')
    if not BACK_TO_COMMIT.search(text):
        problems.append(
            f'{label}: the {site} slice does not send a dirty committed path back to '
            f'Step 2, so finding one before the push leads nowhere')
    if not UNPUSHED_ONLY.search(text):
        problems.append(
            f'{label}: the {site} slice does not limit "exactly the unpushed commits\' '
            f'paths" to a branch with no pushed commits of its own. a feature branch that '
            f'is already pushed lists its pushed commits\' paths too')


def check_commit_msg_slice(problems, label, site, lines, start, stop, mask):
    text = normalise('\n'.join(lines[start:stop]))

    if not STAGED_IS_CHANGE.search(text):
        problems.append(
            f'{label}: the {site} slice does not say the staged diff is the change, so a '
            f'caller that registered its paths by name is not told that is enough')
    if not NO_CHANGES.search(text):
        problems.append(
            f'{label}: the {site} slice does not tell the user to stage the paths they '
            f'want described with `git add -- <paths>`')
    for i, line in enumerate(lines):
        if OLD_NO_CHANGES.search(line):
            problems.append(
                f'{label}: line {i + 1} says "Stage your changes with `git add` first", '
                f'the message that invited the early blanket add')


def check_agent_slice(problems, label, site, lines, start, stop, mask):
    text = normalise('\n'.join(lines[start:stop]))
    fences = fence_text(lines, start, stop, mask)

    if not NOTHING_UNDER.search(text):
        problems.append(
            f'{label}: the {site} slice does not tell the agent it writes nothing under '
            f'the repository. this is the one step in these skills that spawns an agent '
            f'against the working tree, and it said nothing about writing at all')
    if not MKTEMP.search(text):
        problems.append(
            f'{label}: the {site} slice gives the agent no mktemp -d of its own. a '
            f'prohibition leaving no way to do the work is what gets improvised around')
    if not STATUS.search(fences):
        problems.append(
            f'{label}: no fenced command in the {site} slice runs status --porcelain, '
            f'so the read this block calls the stronger half need not be a tree read at '
            f'all — `echo --untracked-files=all` satisfied the flag assertion alone')
    elif not ALL_UNTRACKED.search(fences):
        problems.append(
            f'{label}: the fenced tree read in the {site} slice omits '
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
            for spelling, pattern in BANNED + (('update-index --again --remove', REVERSED),):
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
    commit_checked = 0
    counts = {'base-check': 0, 'flag-checkpoint': 0, 'commit-msg': 0}
    single_sites = ((AGENT_SITE, check_agent_slice, 'base-check'),
                    (CHECKPOINT_SITE, check_checkpoint_slice, 'flag-checkpoint'),
                    (COMMIT_MSG_SITE, check_commit_msg_slice, 'commit-msg'))

    for profile in profiles:
        for skill, site, start_re, stop_re in COMMIT_SITES:
            label = f'{profile}/{skill}'
            sweep_rest(problems, profile, skill)
            lines = read_skill(problems, label, profile, skill)
            if lines is None:
                continue
            found = slice_at(problems, label, site, lines, start_re, stop_re)
            if found is None:
                continue
            start, stop, mask = found
            commit_checked += 1
            check_commit_slice(problems, label, site, lines, start, stop, mask)

        for (skill, site, start_re, stop_re), check, kind in single_sites:
            label = f'{profile}/{skill}'
            lines = read_skill(problems, label, profile, skill)
            if lines is None:
                continue
            found = slice_at(problems, label, site, lines, start_re, stop_re)
            if found is None:
                continue
            start, stop, mask = found
            counts[kind] += 1
            check(problems, label, site, lines, start, stop, mask)

    if not commit_checked or not all(counts.values()):
        tally = ', '.join(f'{n} {kind} slice(s)' for kind, n in counts.items())
        problems.append(
            f'{commit_checked} commit slice(s), {tally} were checked; every count must be '
            f'non-zero or every assertion above passes while asserting nothing')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {commit_checked} commit step(s), {counts["base-check"]} base-check '
          f'section(s), {counts["flag-checkpoint"]} flag checkpoint(s) and '
          f'{counts["commit-msg"]} commit-msg step(s) across '
          f'{len(profiles)} discovered profile(s): '
          f'{", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
