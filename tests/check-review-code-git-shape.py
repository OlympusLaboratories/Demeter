#!/usr/bin/env python3
"""Assert review-code's worktree-reached bash fences carry no captured-git-output shape."""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILL = os.path.join('.claude', 'skills', 'review-code', 'SKILL.md')

SUBST = re.compile(r'\$\(\s*git\b|`\s*git\b')
CD = re.compile(r'(?:^|[^A-Za-z0-9_.-])cd\s')
SUBBED_VAR = re.compile(r'\$\{?(?:REVIEW_WT|BASE_SHA|NAME|DEFAULT_BRANCH|ROOT)\b')
FENCE = re.compile(r'^```')
SHELL_LANGS = frozenset(['bash', 'sh', 'shell', 'zsh', 'console', ''])

STEP0 = re.compile(r'^## Step 0: Resolve What You Are Reviewing\b')
STEP1 = re.compile(r'^## Step 1: Gather the Proposed Changes\b')
STEP1B = re.compile(r'^### Step 1b:')
STEP4B = re.compile(r'^## Step 4b:')
TOP = re.compile(r'^## ')

IN_REPO_WT = '.claude/worktrees/review'
REVIEW_PATH = '~/.claude/review-worktrees'
UNTRUSTED = re.compile(r'<NAME>|<REVIEW_WT>|<file>|<base>|<the argument[^>]*>')
ESCAPED = r"`'\''`"

RULES = """check-review-code-git-shape.py - the captured-git-output shape in review-code's fences,
and the out-of-repo review worktree the Incoming-mode steps depend on.

what it checks, and what each one is written against:

  THE PINNED SHAPE IS A PROXY, AND IS LABELLED ONE. the shape pinned here is a
  git call whose output is captured - $(git ...) or the backtick form. that is
  NOT the isolation guard's trigger, and an earlier draft of this file said it
  was. measured from inside a worktree, against the live guard:

    DEFAULT_BRANCH=$(git symbolic-ref ... | sed ...)   alone      RUNS
    X=`git rev-parse HEAD`                             alone      RUNS
    the same assignment plus `; echo "$DEFAULT_BRANCH"`           refused
    git rev-list --count $(git merge-base ...)..origin/main       refused
    the original Step 0 fence, verbatim                          refused
    the original Step 1 fence, verbatim                          refused

  so the guard judges the WHOLE command's static complexity, and a lone capture
  is under the bar. what the proxy is good for is the regression that actually
  threatens these steps: somebody folding the split calls back into one block,
  which in practice reintroduces a capture because that is how you carry a value
  between statements. pinning the real property - one command per fence - is
  refused deliberately: OLY-283 pinned the shape alone for autopilot's recipe
  for the same reason, and the ticket behind this file says in terms not to add
  a one-command-per-fence rule. so the proxy stays and the MESSAGE no longer
  claims it is the mechanism. pinning a proxy is fine; calling it the mechanism
  is what shipped a false claim with a test defending it

  the prohibition covers EVERY fence in the slice, whatever its language, and
  the positive assertions cover shell fences only. an earlier draft opened only
  on ```bash, so the same capture reintroduced in a ```sh or untagged fence
  passed with the ok line - a false negative in a guard, raised independently by
  the forge's reviewer and by the swarm. covering every fence removes the
  dialect list rather than lengthening it, so there is nothing here to go stale.
  the positive half still needs a language, because a renamed fence must not
  read as a deleted command

  the unit is the FENCE BODY, never the file. review-code's own prose quotes the
  refused shape by name - it has to, since a reader who cannot see the shape
  cannot recognise it - and four other skills plus two AGENTS.md discuss it at
  length. a file-wide grep fires on all of that, which is how a defence ends up
  forbidding the explanation instead of the defect. the Incoming-mode slices
  make this sharper rather than merely true: their prose NAMES the refused
  in-repo review path as the location the step moved away from, so the
  fence-scoped pin on that path is the only form of it that can pass

  FOUR slices are checked, because reachability differs per step and that is the
  whole of OLY-294's finding:

    Step 0  - runs on EVERY invocation, before the mode is known. it carried
              DEFAULT_BRANCH=$(git symbolic-ref ... | sed ...) twice
    Step 1  - Local mode, which is the mode all three callers land in
              (autopilot 5b, fix-linear 6f, fix-freeform 5e all pass no
              argument). it carried the same pair plus a MERGE_BASE=$(...)
    Step 1b - Incoming mode, reached by no skill, so hand-invoked only
    Step 4b - the line-number pin, same mode and the same two literals

  THE STEP 1b GATE FLIPPED, AND THE REASON IS THE HALF WORTH CARRYING. it used
  to say: Step 1b may keep its captures ONLY while a note survives saying the
  mode cannot be driven from a worktree at all, keyed on either a capture or a
  cd/git -C in the slice. that gate was correct for a step with no runnable
  form, and it is the wrong gate for a step that has one - the fix USES git -C,
  so the old gate would have demanded a note stating something now false, which
  is the shape of defence that outlives its own premise

  what measurement established, from inside .claude/worktrees/dylan/OLY-319
  against the live guard, is that THE LOCATION IS THE TRIGGER and not the
  construct:

    git worktree add --detach <in-repo review path> origin/main    RUNS
    git -C <in-repo review path> rev-parse --show-toplevel        refused
    cd <in-repo review path> && git rev-parse ...                 refused
    git worktree add --detach ~/.claude/review-worktrees/... <ref> RUNS
    git -C <out-of-repo worktree> rev-parse --show-toplevel        RUNS
    git -C <out-of-repo worktree> diff --name-status <sha>         RUNS
    git -C <out-of-repo worktree> diff -U0 <sha> -- <f> | grep @@  RUNS
    git -C <out-of-repo worktree> fetch origin <name>              RUNS
    git -C <out-of-repo worktree> checkout --detach FETCH_HEAD     RUNS
    git worktree remove --force <out-of-repo worktree>             RUNS
    cd <out-of-repo worktree> && git rev-parse ...                 RUNS,
                                                       cwd then RESET

  both refusals name the SHARED CHECKOUT, which is a different refusal from the
  too-complex-to-verify one Step 0 is about. a worktree of the same repository
  living outside the repository directory is not the shared checkout, so every
  command the mode needs runs against one

  so the two slices are pinned on four things each, and the asymmetry is
  deliberate - git -C is REQUIRED where it was previously the evidence of a dead
  end, while cd is forbidden where the guard actually ACCEPTS it:

    no capture, because shell state does not survive between calls here any more
    than it does in Step 0, so a value carried in a variable is read back unset

    no `cd `, and this is the assertion with the worst disguise. a cd into the
    out-of-repo worktree is ACCEPTED and the working directory is then reset to
    the session's own worktree, so a cd of its own followed by four git calls
    runs all four against the wrong tree and reports nothing. that is strictly
    worse than the refusal it replaced, which at least said so - a reader
    measuring only whether the command runs concludes cd is fine

    no substituted value read back from a shell variable - $REVIEW_WT, $BASE_SHA,
    $NAME, $DEFAULT_BRANCH, $ROOT - anywhere in the fence, for the same
    no-shell-state reason: the operand has to be a literal, and OLY-264 measured
    separately that a VARIABLE in a REDIRECT operand is refused outright, so a
    reader who hoists the path has two ways to lose. the pattern names those
    variables rather than matching any $ after -C, which fixes it in both
    directions: `git worktree add --detach "$REVIEW_WT"` carries the identical
    reversion and is not a -C call, while `git -C "$HOME/..."` is a form the
    guard accepts and that runs correctly, and the old pattern failed the suite
    over it with a message claiming the operand is read back unset - false for an
    environment variable, and the shape of guard that gets deleted rather than
    fixed

    no occurrence of '.claude/worktrees/review' in any fence, AND at most one in
    Step 1b's prose with none in Step 4b's. the fence half CANNOT CARRY THIS ON
    ITS OWN and an earlier draft thought it could: no fence in either slice holds
    a path at all, only the <REVIEW_WT> placeholder, so a reversion that rewrites
    the PROSE to define <REVIEW_WT> as <repo>/.claude/worktrees/review/<NAME>
    leaves every fence untouched and passes a fence-scoped scan with exit 0. that
    is exactly the reversion this assertion is named for, so the guard was blind
    to its own subject. the prose count is what closes it: the path is allowed
    once, in the sentence recording it as retired, and a definition reverting to
    it would be a second occurrence. the count is a proxy and is labelled one -
    it cannot read intent - but it fires on no correct state, since the retired
    sentence is one occurrence and nothing else needs to name that path

    the prose string EXCLUDES fence bodies, which is what makes every prose
    assertion here mean anything. normalise() used to join every line of the
    slice, so each needle was satisfiable from a fence: `git reset --hard <base
    sha>` in any fence satisfied the 'reset' claim while the blockquote it pins
    was deleted, and the REVIEW_PATH needle was satisfiable by a fence even
    though its own message says the step must say where the worktree goes
    "rather than leaving it to the fences". that was the docstring describing a
    property the code did not have
    in review as a harmless relocation, and puts every command back on the
    refused side of the line the slice exists to stay on

  every value somebody else can choose - the branch name, the worktree path that
  ends in it, a file name - stands in single quotes in every fence, and Steps 0
  and 1b say how to write a single quote inside one. an unquoted apostrophe in
  a branch name stopped the command, and a $(...) in double quotes would run.
  the diff commands pass --submodule=short, and Incoming mode's name HEAD

  the positive half is pinned too, because deleting a command satisfies a
  prohibition. Step 0 must still probe symbolic-ref, must still carry
  'git fetch origin --prune' as a fence OF ITS OWN, and must still test the ref
  with show-ref; Step 1 must still read the merge base and must still write it
  into the diff commands as the <merge base> placeholder; Step 1b must still
  read the repository name through --path-format=absolute --git-common-dir, must
  still read the merge base, must still create the worktree detached, and must
  still reach it with git -C; Step 4b must still reach it with git -C; and BOTH
  Incoming slices must carry <base sha>, without which the pre-fix "$BASE_SHA"
  comes back in all four of their fences with no other assertion firing.
  --show-toplevel answers the WORKTREE, which is the wrong key for a path meant
  to be per-repository, and --path-format=absolute is pinned beside it because
  the bare --git-common-dir prints a RELATIVE .git from a main checkout -
  measured - so dropping it derives an EMPTY repository name everywhere except
  inside a linked worktree, which is the one position the step was first tested
  from. the fetch
  is the interesting one: it was measured to tip the show-ref block over on size
  with the captures already gone, so it is the one split OLY-294 found that the
  ticket itself did not predict

  prose claims are matched over text with blockquote markers stripped and
  whitespace collapsed. the refusal message wraps across a line break in the
  shipped file, so a one-line pin returns zero matches on text that says exactly
  the right thing; and the Step 1b notes are blockquotes, so leaving '>' in
  place made a pure reflow - deleting nothing, rewording nothing - fail a
  correct repo

  Step 1b's prose owes three claims, each the reason for one of the four shape
  assertions, so that removing a reason cannot pass: it must name the SHARED
  CHECKOUT the guard refuses, it must name the out-of-repo path the worktree now
  takes, and it must record that the working directory is RESET after a cd. the
  third is the one nothing else could carry - the shape assertion forbids cd,
  and without the prose the next reader measures a cd, finds it runs, and
  removes the prohibition

  slices are bounded at BOTH ends on content this file independently requires -
  Step 0 ends at the Step 1 heading, Step 1 at the Step 1b heading, Step 1b and
  Step 4b each at the next top-level heading - and an unterminated slice is an
  error rather than a silent fall through to end of file. that is
  check-worktree-home-rule.py's rule one level down and
  check-swarm-opt-in-rule.py's shipped defect: an assertion scoped to a slice is
  only as strong as the slice, and a terminator matching nothing widens it to
  everything below

  headings are not looked for inside fences. a '#' at column zero inside a fence
  ended a slice early once already

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile byte-identical modulo the
  transform, and review-code/SKILL.md is on none of its exemption lists - but it
  compares each copy against its COUNTERPART, so the same edit made identically
  in all three copies is not drift and passes it with every other check green.
  that is the hole this file exists in, the same one
  check-swarm-opt-in-rule.py and check-review-mutation-rule.py were written
  against

  the roster comes from profile_discovery.discover("skills"), the one owner of
  which profiles are real. zero discovered profiles is an error, because that is
  the single state in which every assertion above passes vacuously. the pi
  profile excludes itself - it reaches skills/ through a symlink - and inherits
  the fix through that link
"""


def fail(problems, message):
    problems.append(message)


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            mask[index] = True
            inside = not inside
            continue
        mask[index] = inside
    return mask


def find_one(problems, label, profile, lines, mask, pattern):
    hits = [i for i, line in enumerate(lines)
            if not mask[i] and pattern.match(line)]
    if len(hits) != 1:
        fail(problems, f'{profile}: expected exactly one {label} heading, found {len(hits)}')
        return None
    return hits[0]


def slice_between(problems, profile, label, lines, start, end):
    if end is None or end <= start:
        fail(problems, f'{profile}: the {label} slice is unterminated, so every '
                       f'assertion over it would run to end of file')
        return None
    return lines[start:end]


def fences(region):
    found = []
    lang = None
    current = None
    for line in region:
        if FENCE.match(line):
            if current is None:
                lang = line.strip().strip('`').strip().lower()
                current = []
            else:
                found.append((lang, '\n'.join(current)))
                lang = None
                current = None
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        found.append((lang, '\n'.join(current)))
    return found


def all_bodies(region):
    return [body for _, body in fences(region)]


def shell_bodies(region):
    return [body for lang, body in fences(region) if lang in SHELL_LANGS]


def normalise(region):
    mask = fenced_mask(region)
    stripped = [re.sub(r'^\s*>\s?', '', line)
                for index, line in enumerate(region) if not mask[index]]
    return re.sub(r'\s+', ' ', ' '.join(stripped))


def offending_line(body, pattern):
    return next((line for line in body.splitlines() if pattern.search(line)),
                body.strip().replace('\n', ' ')).strip()


def assert_no_capture(problems, profile, label, bodies):
    for body in bodies:
        if not SUBST.search(body):
            continue
        fail(problems, f'{profile}: {label} captures git output in a fence: '
                       f'{offending_line(body, SUBST)!r}. this step is reached from inside a '
                       f'worktree on every --branch new run, and the block it would rebuild is '
                       f'refused there as too complex to verify. the capture is pinned as a '
                       f'proxy for that regression, not as the guard\'s trigger: read the value '
                       f'in its own call and write it into the next command as a literal, '
                       f'because shell state does not survive between calls')


def assert_no_cd(problems, profile, label, bodies):
    for body in bodies:
        if not CD.search(body):
            continue
        fail(problems, f'{profile}: {label} changes directory in a fence: '
                       f'{offending_line(body, CD)!r}. measured from inside a worktree, a cd '
                       f'into the review worktree is ACCEPTED and the working directory is '
                       f'then reset to the session\'s own worktree - so a cd of its own '
                       f'followed by separate git calls runs them against the wrong tree and '
                       f'reports nothing, which is worse than a refusal. reach the review '
                       f'worktree with git -C <REVIEW_WT> on every call')


def assert_no_variable_target(problems, profile, label, bodies):
    for body in bodies:
        if not SUBBED_VAR.search(body):
            continue
        fail(problems, f'{profile}: {label} reads a substituted value from a shell variable in a fence: '
                       f'{offending_line(body, SUBBED_VAR)!r}. shell state does not survive between '
                       f'calls, so that operand is read back unset \u2014 which is the pre-fix defect '
                       f'this step removed. write the value in as a literal. the pattern names the '
                       f'variables this step told the reader to substitute rather than any $ after '
                       f'-C, so an environment variable like $HOME is not flagged and git worktree '
                       f'add is covered as well as git -C')


def assert_quoted(problems, profile, label, bodies):
    for body in bodies:
        for line in body.splitlines():
            for found in UNTRUSTED.finditer(line):
                if line.count("'", 0, found.start()) % 2 and "'" in line[found.end():]:
                    continue
                fail(problems, f'{profile}: {label} puts {found.group()} in a command outside single quotes: '
                               f'{line.strip()!r}. git accepts a $(...), a backtick and a quote in a branch '
                               f'name, and somebody else chose this one')


def assert_outside_repo(problems, profile, label, bodies):
    for body in bodies:
        if IN_REPO_WT not in body:
            continue
        fail(problems, f'{profile}: {label} names {IN_REPO_WT!r} in a fence: '
                       f'{body.strip().replace(chr(10), " ")!r}. the review worktree lives '
                       f'outside the repository because the isolation guard refuses a git call '
                       f'aimed at the shared checkout - measured both ways, in-repo refused and '
                       f'out-of-repo accepted. moving the path back inside leaves every git -C '
                       f'call in this step refused while every other assertion here still '
                       f'passes')


def assert_present(problems, profile, label, bodies, needle, why):
    if not any(needle in body for body in bodies):
        fail(problems, f'{profile}: {label} no longer carries {needle!r} in any shell fence. '
                       f'{why}')


def assert_prose(problems, profile, label, prose, needle, why):
    if needle not in prose:
        fail(problems, f'{profile}: {label} prose no longer says {needle!r}. {why}')


def assert_prose_at_most(problems, profile, label, prose, needle, limit, why):
    found = prose.count(needle)
    if found > limit:
        fail(problems, f'{profile}: {label} prose names {needle!r} {found} time(s), at most '
                       f'{limit} expected. {why}')


def check(problems, profile, text):
    lines = text.split('\n')
    mask = fenced_mask(lines)

    start0 = find_one(problems, 'Step 0', profile, lines, mask, STEP0)
    start1 = find_one(problems, 'Step 1', profile, lines, mask, STEP1)
    start1b = find_one(problems, 'Step 1b', profile, lines, mask, STEP1B)
    start4b = find_one(problems, 'Step 4b', profile, lines, mask, STEP4B)
    if start0 is None or start1 is None or start1b is None or start4b is None:
        return

    after1b = next((i for i in range(start1b + 1, len(lines))
                    if not mask[i] and TOP.match(lines[i])), None)
    after4b = next((i for i in range(start4b + 1, len(lines))
                    if not mask[i] and TOP.match(lines[i])), None)

    region0 = slice_between(problems, profile, 'Step 0', lines, start0, start1)
    region1 = slice_between(problems, profile, 'Step 1', lines, start1, start1b)
    region1b = slice_between(problems, profile, 'Step 1b', lines, start1b, after1b)
    region4b = slice_between(problems, profile, 'Step 4b', lines, start4b, after4b)
    if region0 is None or region1 is None or region1b is None or region4b is None:
        return

    shell0 = shell_bodies(region0)
    shell1 = shell_bodies(region1)
    shell1b = shell_bodies(region1b)
    shell4b = shell_bodies(region4b)

    for label, bodies in (('Step 0', shell0), ('Step 1', shell1),
                          ('Step 1b', shell1b), ('Step 4b', shell4b)):
        if not bodies:
            fail(problems, f'{profile}: {label} has no shell fence, so every assertion over it '
                           f'would pass vacuously')

    for label, region in (('Step 0', region0), ('Step 1', region1),
                          ('Step 1b', region1b), ('Step 4b', region4b)):
        assert_no_capture(problems, profile, label, all_bodies(region))

    for label, region in (('Step 1b', region1b), ('Step 4b', region4b)):
        bodies = all_bodies(region)
        assert_no_cd(problems, profile, label, bodies)
        assert_no_variable_target(problems, profile, label, bodies)
        assert_outside_repo(problems, profile, label, bodies)

    for label, bodies in (('Step 0', shell0), ('Step 1', shell1), ('Step 1b', shell1b), ('Step 4b', shell4b)):
        assert_quoted(problems, profile, label, bodies)
    for label, region in (('Step 0', region0), ('Step 1b', region1b)):
        if ESCAPED not in normalise(region):
            fail(problems, f'{profile}: {label} does not say to write a single quote inside a value as {ESCAPED}. '
                           f'`it\'s-valid` is a branch name git accepts, and it ends the quoting')
    for label, bodies in (('Step 1', shell1), ('Step 1b', shell1b)):
        assert_present(problems, profile, label, bodies, 'diff --submodule=short <',
                       'with diff.submodule=log git prints a submodule with no diff section, and workflow.js '
                       'then refuses the whole diff')
    for command in ('diff --name-status <base sha> HEAD', 'diff --submodule=short <base sha> HEAD'):
        assert_present(problems, profile, 'Step 1b', shell1b, command,
                       'Incoming mode reviews what the author pushed. with no HEAD the diff is of the working '
                       'tree, which a reused review worktree can have edits in')

    assert_present(problems, profile, 'Step 0', shell0,
                   'git symbolic-ref refs/remotes/origin/HEAD',
                   'a prohibition is satisfied by deleting the command, so the probe is '
                   'pinned alongside it')
    assert_present(problems, profile, 'Step 0', shell0,
                   'git show-ref --verify --quiet',
                   'Step 0 resolves the mode by testing the ref, and that test is what the '
                   'rest of the skill branches on')
    assert_present(problems, profile, 'Step 0', shell0,
                   'origin/ stripped',
                   'the deleted NAME="${ARG#origin/}" stripped a leading origin/, so the '
                   'placeholder that replaced it has to name that strip or an '
                   'origin/-prefixed argument falls through to Local mode')
    assert_present(problems, profile, 'Step 1', shell1,
                   "git merge-base HEAD 'origin/",
                   'Step 1 has to read the merge base before it can write it in')
    assert_present(problems, profile, 'Step 1', shell1,
                   '<merge base>',
                   'shell state does not survive between calls, so the SHA has to reach the '
                   'diff commands as a reader-substituted literal')
    assert_present(problems, profile, 'Step 1b', shell1b,
                   'git rev-parse --path-format=absolute --git-common-dir',
                   'the review worktree path is keyed by repository, and --show-toplevel '
                   'answers the worktree rather than the repository. --path-format=absolute '
                   'is pinned with it because the bare form prints a RELATIVE .git from a '
                   'main checkout, measured, so dropping it derives an empty repository '
                   'name everywhere except inside a linked worktree')
    assert_present(problems, profile, 'Step 1b', shell1b,
                   "git merge-base 'origin/",
                   'Step 1b has to read the base before it can write it in, and its base is '
                   'the merge-base of their branch rather than of HEAD')
    assert_present(problems, profile, 'Step 1b', shell1b,
                   'git worktree add --detach',
                   'the branch is reviewed in a detached worktree or it is not reviewed, so '
                   'the creating command is pinned beside the prohibitions')
    assert_present(problems, profile, 'Step 1b', shell1b,
                   "git -C '<REVIEW_WT>'",
                   'git -C against the literal out-of-repo path is the form that runs from '
                   'inside a worktree, so deleting it is not a way to satisfy the cd ban')
    assert_present(problems, profile, 'Step 4b', shell4b,
                   "git -C '<REVIEW_WT>'",
                   'Step 4b reads the changed ranges out of the same review worktree, and it '
                   'is reached the same way or not at all')
    for label, bodies in (('Step 1b', shell1b), ('Step 4b', shell4b)):
        assert_present(problems, profile, label, bodies,
                       '<base sha>',
                       'shell state does not survive between calls, so the SHA has to reach '
                       'these commands as a reader-substituted literal. without this pin the '
                       'pre-fix "$BASE_SHA" can come back in every fence here with no other '
                       'assertion firing')

    if not any(body.strip() == 'git fetch origin --prune' for body in shell0):
        fail(problems, f'{profile}: Step 0 does not carry "git fetch origin --prune" as a '
                       f'shell fence of its own. measured from inside a worktree, that fetch '
                       f'tips the show-ref block over on size with the captures already '
                       f'removed, so it is a second split this step depends on and not a '
                       f'formatting choice')

    prose0 = normalise(region0)
    if 'too complex to verify' not in prose0:
        fail(problems, f'{profile}: Step 0 does not quote the guard\'s refusal message. the '
                       f'message is pinned rather than paraphrased because a reader who greps '
                       f'the wrong string concludes the refusal is not about them')
    if 'on size' not in prose0:
        fail(problems, f'{profile}: Step 0 does not record that the fetch tips the block over '
                       f'on size. without it the next reader folds the fetch back in, which '
                       f'reintroduces the refusal with no capture present to explain it')

    prose1b = normalise(region1b)
    assert_prose(problems, profile, 'Step 1b', prose1b, 'shared checkout',
                 'the guard refuses a git call aimed at the shared checkout and names it in '
                 'the refusal, which is a different refusal from Step 0\'s. a reader who greps '
                 'the wrong string concludes it is not about them')
    assert_prose(problems, profile, 'Step 1b', prose1b, REVIEW_PATH,
                 'the out-of-repo location is the whole of the mechanism, so the step has to '
                 'say where the worktree goes rather than leaving it to the fences')
    assert_prose(problems, profile, 'Step 1b', prose1b, 'reset',
                 'a cd into the out-of-repo worktree is accepted and the working directory is '
                 'reset afterwards. nothing but this sentence stops the next reader measuring '
                 'the cd, finding it runs, and removing the prohibition on it')
    assert_prose_at_most(problems, profile, 'Step 1b', prose1b, IN_REPO_WT, 1,
                         'the in-repo path belongs here once, in the sentence recording it '
                         'as the location this step moved away from. a second occurrence is '
                         'how the location comes back: the fence scan cannot see it, because '
                         'no fence carries a path at all, so the prose is where a definition '
                         'reverting to the in-repo path would have to appear')
    assert_prose_at_most(problems, profile, 'Step 4b', normalise(region4b), IN_REPO_WT, 0,
                         'Step 4b records no history, so it has no reason to name the '
                         'retired path at all')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('skills')
    if not found:
        print(f'0 problem(s): {vacuous("skills")}')
        return 1

    problems = []
    checked = 0
    for profile in found:
        path = os.path.join(REPO, 'profiles', profile, SKILL)
        if not os.path.isfile(path):
            fail(problems, f'{profile}: no review-code/SKILL.md at {path}, but the profile '
                           f'ships its own .claude/skills')
            continue
        with open(path) as handle:
            text = handle.read()
        check(problems, profile, text)
        checked += 1

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: review-code Step 0 and Step 1 capture no git output, and Steps 1b and 4b reach '
          f'an out-of-repo review worktree with git -C, across {checked} discovered '
          f'profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
