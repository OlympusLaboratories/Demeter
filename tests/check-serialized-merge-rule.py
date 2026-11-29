#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILL = 'skills/autopilot/SKILL.md'

BASE_START = re.compile(r'^### Account for what landed on the base\b')
CLAIM_START = re.compile(r'^### Serialize the merge\b')
HEADING = re.compile(r'^#')
FENCE = re.compile(r'^\s*```')
RECIPE = re.compile(r'```bash\n(.*?)```', re.S)
CAPTURE = re.compile(r'\$\(\s*git\b|`\s*git\b')

RULES = """
tests/check-serialized-merge-rule.py

  several autopilot runs per repository is the normal mode of work, and the
  isolation between them is physical only. each run cuts from a freshly fetched
  default branch and never looks again, then merges independently - so with two
  runs in flight both change requests go green against the base they were cut
  from, both merge, and the second lands on a tree its pipeline never
  evaluated. this checker pins the two halves of the fix in the prose that
  performs them, in every profile.

what the base-check section owes, in every profile

  it names the two trigger commands in a fenced recipe, so the count is
  computed rather than estimated: a fetch, and a rev-list --count from the
  merge-base. assertions are made against the FENCE BODY and never the prose
  around it, because an assertion pointed at the prose describing a command is
  not an assertion about the command - the lesson check-worktree-home-rule.py
  already records.

  it captures NO git output in that recipe - neither $(git ...) nor the backtick
  form. that is NOT the isolation guard's trigger, and an earlier draft of this
  file said it was. this step is reached from inside a worktree on every
  --branch new run - this machine's default - so the recipe shipped prescribing
  a command that could not run at the only place the step runs. measured from
  inside one: the rev-list form built on $(git merge-base ...) is refused, while
  the same rev-list taking the SHA as a literal runs, and so do both scoping
  diffs. the newline is not the trigger - two plain git lines in one call RUN -
  and neither is the capture on its own: a lone DEFAULT_BRANCH=$(git ...) runs,
  the backtick form runs, and a capture followed by a second statement runs,
  while referencing the captured value tips the one pair that differs only by
  that. so the guard judges the WHOLE command's static complexity, and a lone
  capture is under the bar.

  the shape is therefore pinned as a declared PROXY rather than as the
  mechanism. what it is good for is the regression that actually threatens this
  step: somebody folding the split calls back into one block, which in practice
  reintroduces a capture because that is how a value crosses statements. pinning
  the real property - one command per fence - is refused deliberately, because
  it would forbid a shape that works, and OLY-294 declined it by name for the
  sibling checker. pinning a proxy is fine; calling it the mechanism is what
  shipped a false claim with a test defending it.

  it names the WHOLE COMMAND'S STATIC COMPLEXITY as what the guard judges, and
  it does not say the substitution is what offends. that sentence shipped here
  and in the step itself as the mirror image of the newline correction it was
  making, and it survived for weeks because check-transform.py compares each
  copy against its COUNTERPART across profiles - so the same wrong sentence in
  all three copies is not drift, and no assertion looked at it. the positive
  claim is pinned beside the prohibition, because deleting the sentence
  satisfies a prohibition on its own.

  the backtick form is matched alongside $(...) because a backtick capture is
  semantically identical and slipped this checker until OLY-306. the four
  assertions above all survive splitting one fence into three, because
  RECIPE.findall joins every bash fence in the section, which is exactly why
  this one is owed: without it the capture comes back with every other check
  still green.

  it states that ZERO means nothing landed, and names the recorded waiver
  rather than a silent pass. a run that passes this gate silently records
  nothing, and "skipped" with no reason is what canonical() already refuses.

  it names merge-tree AND states that exit 0 does not settle the question. this
  is the load-bearing half: merge-tree reports same-line and adjacent-line
  overlap and reports CLEAN for two branches editing one file 33 lines apart,
  and for two branches editing different files where one breaks the other's
  contract. a section that named merge-tree and stopped there would read as a
  complete check and would be the false negative this whole step exists
  against. so the two clean rows must be present as rows.

  it hands the semantic question to ONE agent, and says so. Rule 18 bounds
  swarms, and a panel per merge is the over-correction that rule exists to
  name - the ticket asked for one reader and the prose has to say one.

  it routes a finding through the review path rather than straight to a fix,
  because a change made at the merge boundary is a change nobody reviewed.

  and it places the merge, pushes it before routing, and bounds where the
  finding may point - the three halves of the reason that routed finding could
  not anchor. the poster anchors to the change request's PUSHED head and is
  forbidden from pushing by its own rule, so a finding computed on a tree ahead
  of that head cites a line the forge refuses and degrades to a note with no
  line on it. measured on one run: the base merge sat local and unpushed when
  the finding was posted, and the surviving thread carries that file and line
  1, the file-level sentinel, with the line it cited discarded. the write's own
  report is not the evidence either way - the position fields on the thread are,
  read back with the shape the adapter documents.

  the merge is what the section had to place rather than merely allow. the step
  prescribed two diffs and one agent, and a run answering "do these interact"
  merged the base in because reading the merged file settles it where comparing
  two diffs guesses - so the merge happened, unprescribed, and the step named a
  local merge only as a hazard. the ordering is load-bearing in one direction:
  after the count, never before, because merging moves the merge-base and
  returns that count to zero with the work still owed.

  the zero-count path must keep gaining no push, and that clause is the
  reversion with the best disguise. only a non-zero count can produce a finding
  and step 3 pushes on that path anyway, so bringing the push forward is the
  same push taken earlier rather than a new one - delete the sentence saying so
  and the push reads as unconditional, which re-breaks the zero-count path a
  sibling ticket exists to protect.

  the location bound rests on a measurement rather than on taste, and it is
  what rules out "push first and it anchors" as the whole fix. driven in a
  planted repository: a line the base contributed appears in the change
  request's own diff zero times BEFORE the base merge and zero times after,
  while this branch's own line appears in both. the merge moves the merge-base,
  so the sibling's lines stand on both sides of the three-dot diff and leave
  it. such a finding therefore has no line to anchor to however the push is
  ordered, which is why the deliberate file-level anchor is pinned beside the
  push rule rather than instead of it - and why the honest reason is recorded
  in the report, the poster's own step already requiring every unanchored note
  to name one.

  naming create-diff-comment here is safe where naming a label subcommand is
  not. both forge adapters carry it, with the same <line|-> contract and the
  same anchored and fallback_reason fields - checked rather than assumed. the
  forge's own rejection text is deliberately NOT quoted: the transform rewrites
  forge vocabulary only, so one forge's error string is a fixed point and would
  ship unchanged onto a profile hosted on the other.

  it is reachable on a held run. the --merge false exit sits inside Step 9, so
  a base-check section placed after it would be unreachable on exactly the
  profile whose default is --merge false - while the gate still refuses the
  ready hand-over. the section must therefore come BEFORE the flag check, and
  that ordering is asserted by line number rather than by prose.

what the claim section owes, in every profile

  it reads merge_claim_label from skill-env.sh and treats EMPTY as "this forge
  serializes merges itself", never as a missing capability to work around. that
  is the empty-value rule the skills already follow, and it is what lets one
  prose path serve a forge with merge trains and a forge with none.

  it names no subcommand. the two forge helpers are not symmetric and the label
  subcommands exist on one of them, while this file is transform-enforced
  across profiles and the transform rewrites forge vocabulary only - so a
  subcommand named here would arrive unchanged on a helper that does not carry
  it. the section must point at the helper's own help output instead.

  it states that the claim is ADVISORY and that the check-then-set race is
  accepted. two runs can both read "no label" in the same second, and a section
  claiming otherwise would make the base check look optional when it is the
  thing that catches the race.

  it does NOT say the window is "the milliseconds between the list call and the
  apply call", and it carries the measured figure instead. that sentence was a
  risk assessment and it was wrong by three orders of magnitude: measured on
  this forge by applying a throwaway label and polling both endpoints, the
  filtered listing the helper reads lagged the write by 1.3, 2.7 and 6.4
  seconds on three runs, and went on reporting a RELEASED label for a further
  1.9 to 3.0. the per-issue labels endpoint and the events endpoint that
  carries claimed_at were both consistent immediately, 3 of 3 and 2 of 2. so
  the window is the index lag rather than the gap between two calls, and the
  defect is not pagination - api_get_all sends per_page=100 and returns on a
  short batch, so one labelled change request yields a one-item first page and
  zero bytes came from the API. both halves are asserted, because "seconds
  rather than milliseconds" with no reading behind it is the same unearned
  assessment in a smaller font.

  it tells a waiting run to take NO label. re-applying restamps that run's own
  claimed_at on every poll, which sends it to the back of the very order it is
  waiting in - the starvation defect a sibling ticket owns, manufactured by
  this fix rather than merely left alone. it is also why the first read is kept
  rather than replaced by claim-then-resolve: a claim a few seconds old is past
  the lag and reliably visible, so that read answers the common case.

  it names the SETTLE before the deciding re-read, and the tie-break's TWO
  keys. these fail together and are asserted separately. both runs in a tie
  have to see each other before either can yield, and the listing cannot show
  them for up to the measured 6.4 seconds, so an immediate re-read resolves
  nothing and any ordering below it never fires. and claimed_at is
  second-granular - the two claims that actually collided here were one second
  apart, while runs queued on one claim wake within a poll of the same release
  - so two claims in the same second is ordinary and earliest-wins ALONE leaves
  a genuine tie unresolved with both runs proceeding, which is the defect
  rather than a remainder of it. the change request number is unique and
  totally ordered, so the pair of keys always names exactly one winner, both
  runs compute the same answer from the same listing, and the rule is
  asymmetric so it cannot livelock. the loser must RELEASE rather than merely
  wait, or two holders stay in the listing and the next run to arrive orders
  against a claim nobody is acting on.

  it says this run's own holding is answered by the write and never by the
  listing. the write now reads the label back off the change request before
  reporting success and hands back the claimed_at it established - which
  matters because the one stamp the tie-break needs about ITSELF was previously
  only obtainable from the lagging index, the subcommand's own usage text
  having sent the caller there for it.

  it names step 5's predicate failure as EXCLUSIVITY and not presence, in those
  words, and gives the test as well as the property. "do I still hold it" is
  satisfied for every holder in a tie, so both confirmations succeeded and both
  runs merged; a predicate that cannot separate two holders is not a check. the
  contrast is pinned as the phrase because both words appear elsewhere in this
  slice once the fix lands, and "sole holder" is asserted beside it because a
  section naming the property without the test is the one that shipped.

  it states the residual the ordering does NOT close: a label says when it was
  applied and never that its holder is alive. the TTL covers a claim a killed
  session left behind, nothing covers the converse, and a two-holder listing
  fits a genuine tie and an abandoned claim equally well. a section claiming
  the ordering turned the label into a mutex would be the over-statement this
  file keeps recording.

  it says a stale claim is overridden rather than waited on, and names the
  timestamp it judges that by. a killed session must not wedge every future
  merge in the repository, and a TTL with no clock to read is not a TTL.

  it says the merge is direct where the claim is held. auto-merge fires on the
  forge's own schedule, which cannot be sequenced from outside the forge, so
  the claim could be released while the merge had not happened.

  it releases the claim on the way out of a failure too, or the next run in
  that repository waits on a claim nobody holds.

  it names the ZERO case in the numbered sequence, and says the verdict read
  survives it. the sequence was written for the non-zero case it exists to
  handle, and the zero case fell through it: step 2 reads nothing landed, so
  the merge in step 3 is already up to date and there is no commit to push and
  no pipeline to wait for - while step 4 waited on that push's pipeline and
  closed by saying the late verdict read is "not satisfied by having run before
  this step pushed", which with no push is unsatisfiable by construction. zero
  is the COMMON case: a repository with one run in flight reads it every time,
  which the base-check section says itself two paragraphs earlier. the literal
  reading does not hang, which is why it survived - forge-watch reports the
  original push's already-green checks, so the step is satisfied with exactly
  the stale reading it exists to forbid. the two halves are asserted
  separately, because the verdict read is the half that would be lost in the
  edit and it is the one with teeth: a reviewer can report between the base
  check and the merge whether or not anything was pushed, so on the no-push
  path it is discharged by a plain status call rather than by a pipeline wait.

  it distinguishes a refused ARMING from a refused merge, says the fallback is
  the direct merge rather than a retry, and says that falling back relaxes no
  gate. three separate assertions for one defect, because the section's only
  failure clause was about the merge call and arming happens one call earlier:
  measured on this repository, pr-auto-merge answers "Auto merge is not allowed
  for this repository" and the repository reports allow_auto_merge false, so
  the third merge bullet is not a path there at all. a retry waits forever,
  the answer being a repository setting rather than a transient state. and the
  fallback must not read as licence: auto-merge is partly safe because the
  forge re-checks its own conditions at the moment it fires, a direct merge has
  no such re-check, and the late verdict read is what substitutes for it.
  require_human_approval cannot carry that last assertion, being pre-existing
  prose inside this same slice.

every assertion names the sentence, never a word that appears twice

  this cost three rounds of mutation testing to get right, and the failures
  were all one failure: a word asserted in a slice that carries it twice is not
  an assertion. measured, by deleting the thing and watching the checker pass -

    "different files"     also appears in the prose beneath the table, so the
                          cross-file ROW could be deleted. both rows are now
                          matched as rows, and their exit-0 cells are read
    "zero"                matches inside "non-zero" one paragraph later, since
                          a hyphen is a word boundary
    "merge **directly**"  is what the infrastructure bullet above says for its
                          own unrelated reason, so the claim's bullet could go
    "failure"             also matches the refused-merge paragraph below
    "race"                also matches the auto-merge bullet's "no race", which
                          is about a different race entirely
    "push"                appears four times in the slice on its own, so the
                          zero case is pinned as "nothing to push"
    "arming"              also matches the closing watch paragraph, which is
                          about an arming that SUCCEEDED, so the distinction is
                          pinned as the whole sentence
    "require_human_       is pre-existing prose in this slice, so it cannot
     approval"            assert that the direct-merge fallback relaxes no gate

  the slice is wider than it looks, which is why: the claim section runs to
  "### 9a", so it swallows the require_human_approval paragraph and all three
  merge bullets. that is intended - the bullets are part of what this pins -
  but it means every pattern competes with pre-existing prose.

slice boundaries, masked at both ends

  an assertion scoped to a slice is only as strong as the slice, and NEITHER
  END is looked for inside a fenced block. a shell comment in a ``` fence
  matches HEADING, so an unmasked terminator search would end a slice early
  and silently drop every assertion past it; a fenced example quoting an
  anchor would count as a second anchor and fail a repository whose prose is
  entirely correct.

  the start half was a shipped defect rather than a precaution, and this file
  hid it better than its siblings did: the start search lives in find_one and
  the terminator search in slice_from, which computes a mask of its own, so
  the guarded half and the unguarded half were not even in the same function.
  a fenced quotation of "### Account for what landed on the base" or
  "### Serialize the merge" failed with "2 ... heading(s); expected exactly 1".
  measured by copying the real profiles/ tree, planting a ```markdown
  quotation of each anchor above the real one and running main(): exit 0
  before, exit 1 after, in all three profiles. find_one now computes the mask
  and consults it.

  the mask is computed twice per section, once in each function. that is a
  linear scan over one file and deliberate: threading one mask from main()
  through both signatures is the shape check-review-code-git-shape.py takes,
  and the smaller diff is the one a reviewer can check against the two sibling
  fixes in check-swarm-opt-in-rule.py and check-feedback-superset-rule.py.
  the real answer is one slice_at in a shared module rather than five copies,
  which is what let this half be repaired in one of them and left in three.

what it deliberately does not check

  whether a run obeyed any of it. nothing reachable from a test observes a
  merge, a label or an agent being spawned, which is the same reason the
  re-auth gate shipped without a Stop interlock. the mechanical half lives in
  run-checklist.py and is pinned by check-run-checklist.py and
  check-checklist-gate.py; this checker pins the instructions.

  the helper's subcommands. check-api-help-shape.py owns those, including the
  rule that a subcommand nobody classified fails rather than shipping blank.

why a separate checker at all

  check-transform.py compares each file against its COUNTERPART ACROSS
  PROFILES and never two sections against each other, so a claim section
  reworded into prose that drops the advisory sentence identically in all three
  profiles is not drift and passes every existing check.

  the profile list is derived, not written down:
  profile_discovery.discover("skills", "scripts") answers it. BOTH are named
  because this checker asserts about autopilot/SKILL.md AND about
  scripts/skill-env.sh, so discovering on skills alone would admit a profile
  owning skills without scripts and then die on a path that is not there. zero
  discovered profiles is an error, that being the state in which every
  assertion above would pass vacuously.
"""


def fenced_mask(lines):
    mask = []
    inside = False
    for line in lines:
        if FENCE.match(line):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def read_lines(problems, label, path):
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def find_one(problems, label, what, lines, start_re):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    return starts[0]


def slice_from(problems, label, what, lines, start, end_res):
    mask = fenced_mask(lines)
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return '\n'.join(lines[start:i])
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def flat(text):
    return ' '.join(text.split())


def want(problems, label, what, text, pattern, why):
    if not re.search(pattern, flat(text), re.I):
        problems.append(f'{label}: the {what} section does not {why}')


def check_base_section(problems, label, lines, start):
    section = slice_from(problems, label, 'base-check', lines, start, (HEADING,))
    if section is None:
        return 0

    recipes = RECIPE.findall(section)
    if not recipes:
        problems.append(f'{label}: the base-check section carries no fenced bash '
                        f'recipe, so its commands are described rather than given')
        return 1
    body = '\n'.join(recipes)
    if 'rev-list --count' not in body or 'merge-base' not in body:
        problems.append(f'{label}: the base-check recipe does not compute the '
                        f'count with rev-list --count over a merge-base, so the '
                        f'trigger is estimated rather than measured')
    if 'fetch' not in body:
        problems.append(f'{label}: the base-check recipe does not fetch first, so '
                        f'the count is taken against a ref as stale as the tree')
    if 'merge-tree' not in body:
        problems.append(f'{label}: the base-check recipe does not run merge-tree, '
                        f'which is the one mechanical check available here')
    if CAPTURE.search(body):
        problems.append(f'{label}: the base-check recipe captures git output - '
                        f'$(git ...) or the backtick form. that is pinned as a '
                        f'declared proxy and not as the isolation guard\'s '
                        f'trigger: a lone capture runs, and what the guard '
                        f'refuses is the whole command\'s static complexity. the '
                        f'regression it stands in for is somebody folding the '
                        f'split calls back into one block, which reintroduces a '
                        f'capture because that is how a value crosses '
                        f'statements - and that block is refused from inside a '
                        f'worktree on every --branch new run, which is the only '
                        f'place this step runs. read the merge base in its own '
                        f'call and write the SHA in as a literal')

    want(problems, label, 'base-check', section,
         r"whole\s+command's\s+static\s+complexity",
         "name the whole command's static complexity as what the guard judges. the step "
         'used to say the substitution is what offends, and that is false - a lone '
         'capture runs in both syntaxes - so the sentence sent a reader away with the '
         'mirror image of the correction it was making about the newline')
    if re.search(r'substitution\s+is\s+what\s+offends', section, re.I):
        problems.append(f'{label}: the base-check section still says the substitution is '
                        f'what offends. a lone capture RUNS, so the claim is false, and '
                        f'an identical reword across all three profiles is not drift - '
                        f'check-transform.py compares each copy against its counterpart, '
                        f'so nothing but this assertion catches it coming back')

    want(problems, label, 'base-check', section,
         r'Zero means nothing landed',
         'say in its own sentence what a count of zero means, rather than leaving '
         'the word to be matched inside "non-zero"')
    want(problems, label, 'base-check', section, r'basecheck=skipped:',
         'name the recorded waiver, so a pass is never silent')
    want(problems, label, 'base-check', section, r'basecheck=done',
         'name the tick that discharges it')
    want(problems, label, 'base-check', section, r'[Nn]othing derives this for you',
         'say outright that the item is not derived. the first draft derived it from '
         'a local commit count, which reads zero on every freshly cut branch, so the '
         'watcher first poll recorded a permanent waiver and the gate was inert')
    want(problems, label, 'base-check', section, r'under the claim',
         'say that a merging run reads again under the claim, since this early read '
         'runs before the claim is held and can be overtaken')
    for row, what in ((r'^\|\s*Same file, 33 lines apart\s*\|', 'same-file-distant-lines'),
                      (r'^\|\s*Different files\b[^|]*\|', 'cross-file')):
        found = [line for line in section.split('\n') if re.match(row, line, re.I)]
        if not found:
            problems.append(f'{label}: the base-check section carries no {what} '
                            f'table row, so the two outcomes merge-tree reports '
                            f'CLEAN are described rather than tabulated')
            continue
        if '**0**' not in found[0] or '**no**' not in found[0]:
            problems.append(f'{label}: the {what} row does not record exit 0 and '
                            f'not-reported, which is the whole reason the row is '
                            f'there: {found[0].strip()}')
    want(problems, label, 'base-check', section,
         r'\*\*One agent, not a panel\*\*|one agent, not a panel',
         'bound the reader to one agent, which Rule 18 requires')
    want(problems, label, 'base-check', section, r'Rule 18',
         'cite Rule 18 for that bound')
    want(problems, label, 'base-check', section, r'fix-feedback',
         'route a finding through the review path rather than straight to a fix')
    want(problems, label, 'base-check', section, r'Step 6',
         'name the step a finding routes to')
    want(problems, label, 'base-check', section, r'merged tree',
         'say the semantic question is asked against the MERGED tree. the two diffs '
         'say what each side changed and whether they interact is a question about '
         'the tree they make together, which is why a run answers it by merging - '
         'so the merge has to be placed by this section rather than improvised')
    want(problems, label, 'base-check', section, r'appears \*\*zero\*\* times',
         'carry the measurement that a line the base contributed is in the change '
         "request's diff zero times, before the base merge and after it. that is "
         'the half which rules out "push first and it anchors" as the whole fix: '
         'the merge moves the merge-base and leaves the sibling lines on both '
         'sides, so no ordering repairs such a finding and file level is the only '
         'honest anchor for it')
    want(problems, label, 'base-check', section,
         r"has to name a line on this branch's side",
         "require the finding's file:line to be on this branch's side of the merged "
         'tree. that is the line a reviewer would change and the only one that can '
         'anchor. "anchor" appears four times in this slice on its own, so the rule '
         'is pinned as its own sentence')
    want(problems, label, 'base-check', section, r'Push that merge before routing',
         'say the merge is pushed BEFORE a finding is routed. fix-feedback anchors '
         'each finding to the pushed head and is forbidden from pushing by its own '
         'Rule 2, so the push is this step\'s or it is nobody\'s - and a finding '
         'routed from an unpushed merge is refused and degrades to a note with no '
         'line, which is the whole defect')
    want(problems, label, 'base-check', section, r'No path gains a push',
         'state that no path gains a push by that ordering. only a non-zero count '
         'can produce a finding and step 3 pushes on that path anyway, so this is '
         'the same push taken earlier - delete the clause and the push reads as '
         "unconditional, which re-breaks OLY-296's zero-count path")
    want(problems, label, 'base-check', section, r'in place of the line',
         'name the deliberate file-level anchor, the helper taking "-" in place of '
         'the line. letting the line be rejected instead reaches the same comment '
         'through a refusal while reporting a line the reader cannot use')
    return 1


def check_claim_section(problems, label, lines, start):
    section = slice_from(problems, label, 'claim', lines, start, (HEADING,))
    if section is None:
        return 0

    want(problems, label, 'claim', section, r'merge_claim_label',
         'read the claim label out of the per-machine seam')
    want(problems, label, 'claim', section, r'\bempty\b',
         'say what an empty value means')
    want(problems, label, 'claim', section,
         r'serializes merges itself|serialises merges itself',
         'treat an empty value as the forge doing this already, rather than as '
         'a capability to work around')
    want(problems, label, 'claim', section, r'skill-env\.sh get api_script',
         'point at the helper resolved through the seam')
    want(problems, label, 'claim', section, r'\bhelp\b',
         'send the reader to the helper own derived subcommand list')
    want(problems, label, 'claim', section, r'advisory',
         'state that the claim is advisory')
    want(problems, label, 'claim', section, r'check-then-set race',
         'name the check-then-set race it accepts by name, rather than relying on '
         'the auto-merge bullet below it saying "no race" about something else')
    want(problems, label, 'claim', section, r'claimed_at',
         'name the timestamp a stale claim is judged by')
    want(problems, label, 'claim', section, r'overrid',
         'say that a stale claim is overridden rather than waited on')
    want(problems, label, 'claim', section, r'three hours',
         'name a TTL that exceeds the longest legitimate hold. the sequence holds '
         'the claim across a whole pipeline, so a one-hour threshold overrode live '
         'holders and let two runs merge at once')
    want(problems, label, 'claim', section, r'[Nn]ever override on the age alone',
         'refuse to override on age alone, since the age is not evidence the holder '
         'is dead')
    want(problems, label, 'claim', section, r'green pipeline is not consent',
         'require the verdict to be re-read after the push this sequence makes, in '
         'its own words rather than by citing the subsection above - that citation '
         'survives deleting the obligation, which is how this was measured')
    want(problems, label, 'claim', section, r'[Dd]o not name a destination here',
         'refuse to name where a blocking verdict goes, and defer to the blocking-'
         'verdict section instead. naming Step 6 branch 1 unconditionally is the '
         'sentence that section was reworded to remove: a review that assessed '
         'nothing carries no finding, so fix-feedback has nothing to work with and '
         'the ladder is what applies. a merge commit provokes exactly that case')
    for bad in (r'goes to \*\*Step 6 branch 1\*\* exactly as',
                r'goes to Step 6 branch 1 exactly as'):
        if re.search(bad, flat(section)):
            problems.append(
                f'{label}: the claim section routes a blocking verdict to Step 6 '
                f'branch 1 unconditionally. that is the form the blocking-verdict '
                f'section above was reworded to remove, and this reintroduces it '
                f'below the fix')
    want(problems, label, 'claim', section, r'nothing to push',
         'name the zero case in the merge sequence and say there is nothing to push. '
         'zero is the ordinary reading on a repository with one run in flight, and '
         'the sequence as first written sent that run to a pipeline wait on a push '
         'it never made - which forge-watch answers from the ORIGINAL push\'s '
         'already-green checks, so it does not hang, it reports stale state and '
         'looks correct')
    want(problems, label, 'claim', section, r'owed on every path',
         'state that the verdict re-read survives the skipped push. the push and the '
         'verdict read were welded into one numbered step, so dropping the push on a '
         'zero count reads as dropping the read with it - and that is the half with '
         'teeth, a reviewer being able to report between the base check and the merge '
         'whether or not anything was pushed')
    want(problems, label, 'claim', section,
         r'refused arming is not a refused merge',
         'distinguish a refused auto-merge arming from a refused merge. they are '
         'separate calls one step apart with different recoveries, and the only '
         'failure clause in the section is about the merge call - which is what left '
         'the arming case uncovered. "arming" alone also matches the closing watch '
         'paragraph, which is about an arming that succeeded')
    want(problems, label, 'claim', section, r'never a retry',
         'say the fallback is the direct merge and NOT a retry. the auto-merge call '
         'refuses identically every time because the answer is a repository setting '
         'rather than a transient state, so a run that retries waits forever on a '
         'state that cannot change')
    want(problems, label, 'claim', section, r'does not relax any gate',
         'state that falling back to the direct merge relaxes no gate. auto-merge is '
         'partly safe because the forge re-checks its own conditions when it fires '
         'and a direct merge has no such re-check, so the third branch must not read '
         'as licence to merge eagerly. require_human_approval cannot carry this '
         'assertion - it is pre-existing prose inside this slice')
    want(problems, label, 'claim', section, r'[Rr]e-read the claim',
         'require the claim to be re-read before the merge call, since the wait in '
         'front of it is long enough for another run to have overridden it')
    want(problems, label, 'claim', section, r'cannot see the tie',
         'state that the base check cannot see a simultaneous claim. it catches a '
         'sibling that already landed, and in a tie neither run has pushed')

    if re.search(r'the milliseconds between the list call and the apply call',
                 flat(section)):
        problems.append(
            f'{label}: the claim section still says the race window is the '
            f'milliseconds between the list call and the apply call. measured on '
            f'this forge, the filtered listing lags a write by 1.3 to 6.4 seconds '
            f'and reports a released label for a further 1.9 to 3.0, so the window '
            f'is the index lag and not the gap between two calls. the sentence '
            f'reads as a risk assessment and understates the exposure by three '
            f'orders of magnitude')
    want(problems, label, 'claim', section,
         r"index's lag rather than the gap between two calls.{0,400}6\.4 seconds",
         'carry the measured lag as a figure IN THE ADVISORY BULLET, which is the '
         'sentence the correction is about. the figure alone appears twice in this '
         'slice once step 1 also carries it, so a bare "6.4 seconds" is satisfied by '
         "step 1's copy and the bullet can drop its measurement with this checker "
         'green - the vacuity class this file enumerates. the bullet clause and the '
         'figure are therefore required together, in that order')
    want(problems, label, 'claim', section,
         r'wait at least ten seconds after applying the label.{0,600}6\.4 seconds|'
         r'6\.4 seconds.{0,600}wait at least ten seconds after applying the label',
         "carry the figure in step 1's settle paragraph too, beside the instruction it "
         'justifies. ten seconds is only defensible next to the reading it is derived '
         'from, and this is the occurrence the assertion above deliberately cannot see')
    want(problems, label, 'claim', section, r'[Tt]ake no label while you wait',
         'say a waiting run applies no label. re-applying restamps its own claimed_at '
         'on every poll and sends it to the back of the order it is waiting in, which '
         'is the starvation defect a sibling ticket owns - so this fix must not '
         'manufacture it')
    want(problems, label, 'claim', section,
         r'wait at least ten seconds after applying the label',
         'name the settle before the deciding re-read. both runs in a tie have to see '
         'each other before either can yield, and the listing cannot show them for up '
         'to the measured 6.4 seconds - so an immediate re-read resolves nothing and '
         'the ordering below it never fires')
    want(problems, label, 'claim', section,
         r'earliest claim wins, and an equal timestamp is broken by the lower '
         r'change request number',
         'give the tie-break both of its keys in one sentence. claimed_at is '
         'second-granular and queued runs converge on one instant, so earliest-wins '
         'alone leaves a genuine tie unresolved with both runs proceeding - which is '
         'the defect rather than a remainder of it. the number is unique, so the pair '
         'always names exactly one winner')
    want(problems, label, 'claim', section, r'is not the winner releases its own label',
         'say the loser releases its own label rather than merely waiting. a run that '
         'holds a losing claim and waits leaves two holders in the listing, so the '
         'next run to arrive orders against a claim nobody is acting on')
    want(problems, label, 'claim', section,
         r'answered by the write, never by the listing',
         "say this run's own holding comes from the verified write and not the "
         'listing. the write reads the label back off the change request and hands '
         'back the claimed_at, so the one stamp the tie-break needs about ITSELF no '
         'longer comes from the index that lags - which is where the subcommand used '
         'to send the caller for it')
    want(problems, label, 'claim', section,
         r'exclusivity and not presence',
         "name step 5's predicate failure in those words. do I still hold it is "
         'satisfied for EVERY holder in a tie, so both confirmations succeeded and '
         'both runs merged; a predicate that cannot separate two holders is not a '
         'check. "presence" and "exclusivity" each appear elsewhere in this slice '
         'once this fix lands, so the contrast is pinned as the phrase')
    want(problems, label, 'claim', section, r'sole holder',
         'say step 5 proceeds only as the sole holder or the ordering winner. '
         '"exclusivity" names the property and this names the test, and a section '
         'naming the property without the test is the one that shipped')
    want(problems, label, 'claim', section,
         r'[Oo]nly a live claim is in that ordering',
         'carve the stale claim out of the ordering. overriding a stale claim and '
         'leaving its label in place hands it the win on its earlier timestamp, so '
         'the overriding run releases its own label to a dead claim and comes back '
         'round for ever - wedging the repository on exactly the claim the TTL exists '
         'to clear. the ordering and the TTL are each correct alone and only the '
         'carve-out makes them compose')
    want(problems, label, 'claim', section,
         r'[Oo]verriding one means removing its label',
         'say in the TTL bullet that an override REMOVES the label, rather than '
         'proceeding alongside it. "override" was undefined, and the reading that '
         'leaves the dead label in the listing is the one that loops - so the action '
         'has to be named where the TTL is stated and not only where the ordering is')
    want(problems, label, 'claim', section,
         r'never that its holder is alive',
         'state the residual the tie-break does not close. the TTL covers a claim a '
         'killed session left behind and nothing covers the converse, and a '
         'two-holder listing fits a genuine tie and an abandoned claim equally well - '
         'so a section claiming the ordering made the label a mutex would be the '
         'over-statement this file keeps recording')
    direct = [line for line in section.split('\n')
              if 'claim was taken' in line and 'directly' in line]
    if not direct:
        problems.append(
            f'{label}: no bullet in the claim section says the merge is direct '
            f'WHERE THE CLAIM WAS TAKEN. the infrastructure bullet above says '
            f'"merge directly" for its own reason, so a bare search for that '
            f'phrase passes with this bullet deleted')
    want(problems, label, 'claim', section, r'[Rr]eleas',
         'say the claim is released')
    want(problems, label, 'claim', section,
         r'release on the way out of a failure',
         'release the claim on the way out of a failure too, in those words - '
         '"failure" alone also matches the refused-merge paragraph below')

    want(problems, label, 'claim', section,
         r'that merge and its push have already happened',
         'say in step 3 that a finding routed by step 2 already took this merge and '
         'its push. without it the two sections disagree about who pushes, and the '
         'reader most likely to look here is one that has just routed a finding')
    for name in ('pr-label-add', 'pr-label-remove', 'pr-label-check',
                 'prs-with-label'):
        if name in section:
            problems.append(
                f'{label}: the claim section names the subcommand {name}. this '
                f'file is transform-enforced across profiles and the transform '
                f'rewrites forge vocabulary only, so the name arrives unchanged '
                f'on a helper that does not carry it; derive it from help instead')
    return 1


def check_order(problems, label, lines, base_at, claim_at):
    flag = [i for i, line in enumerate(lines)
            if line.startswith('**Check `--merge` before anything else')]
    if len(flag) != 1:
        problems.append(f'{label}: {len(flag)} --merge flag checks in Step 9; '
                        f'expected exactly 1')
        return
    if base_at > flag[0]:
        problems.append(
            f'{label}: the base-check section sits after the --merge false exit, '
            f'so a held run never reads it - while tick still refuses the ready '
            f'hand-over until basecheck is discharged')
    if claim_at < flag[0]:
        problems.append(
            f'{label}: the claim section sits before the --merge false exit, so a '
            f'held run would take a merge claim it never releases')


def check_seam(problems, profile):
    label = f'{profile}/scripts/skill-env.sh'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts',
                        'skill-env.sh')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0
    declared = [line for line in lines
                if re.match(r'\s*"merge_claim_label"\s*:', line)]
    if len(declared) != 1:
        problems.append(f'{label}: {len(declared)} merge_claim_label defaults; '
                        f'expected exactly 1. this key is the seam the whole '
                        f'feature turns on, and check-transform.py exempts this '
                        f'file, so nothing else compares it across profiles')
        return 0
    value = re.search(r':\s*"([^"]*)"', declared[0])
    if value is None:
        problems.append(f'{label}: merge_claim_label is not a string literal, so '
                        f'the absent case cannot be expressed: {declared[0].strip()}')
        return 0
    forge = [line for line in lines if re.match(r'\s*"forge"\s*:', line)]
    if len(forge) != 1:
        problems.append(f'{label}: {len(forge)} forge defaults; expected exactly 1')
        return 0
    github = '"github"' in forge[0]
    claimed = bool(value.group(1).strip())
    if github and not claimed:
        problems.append(
            f'{label}: forge is github and merge_claim_label is empty, so nothing '
            f'serializes the merge there. GitHub has no merge queue on this plan '
            f'and auto-merge is off, so an empty value means parallel runs land on '
            f'bases their pipelines never evaluated')
    if not github and claimed:
        problems.append(
            f'{label}: forge is not github and merge_claim_label is set, so the run '
            f'takes a claim on a forge whose merge trains already serialize the '
            f'merge - two mechanisms for one property')
    return 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES.strip())
        return 0

    problems = []
    profiles = discover('skills', 'scripts')
    if not profiles:
        print('1 problem(s):')
        print('  ' + vacuous('skills', 'scripts'))
        return 1

    checked = 0
    for profile in profiles:
        label = f'{profile}/{SKILL}'
        path = os.path.join(REPO, 'profiles', profile, '.claude', SKILL)
        lines = read_lines(problems, label, path)
        if lines is None:
            continue
        base_at = find_one(problems, label, '"Account for what landed on the base" '
                           'heading(s)', lines, BASE_START)
        claim_at = find_one(problems, label, '"Serialize the merge" heading(s)',
                            lines, CLAIM_START)
        if base_at is None or claim_at is None:
            continue
        checked += check_base_section(problems, label, lines, base_at)
        checked += check_claim_section(problems, label, lines, claim_at)
        check_order(problems, label, lines, base_at, claim_at)
        checked += check_seam(problems, profile)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} section(s) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
