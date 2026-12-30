#!/usr/bin/env python3
import glob
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, merge_claim_label, vacuous

MERGE = 'skills/autopilot/merge.md'
QUEUE = 'skills/autopilot/merge-queue.md'
SWEPT = ('autopilot', 'pause', 'unpause')

BASE_START = re.compile(r'^### Account for what landed on the base\b')
CLAIM_START = re.compile(r'^### Serialize the merge\b')
POINTER = re.compile(r'^\*\*On a merging run, open `~/\.claude/skills/autopilot/merge-queue\.md` now')
MERGE_START = re.compile(r'^### Merge it, once every gate is clear\b')
HEADING = re.compile(r'^#')
FENCE = re.compile(r'^\s*```')
RECIPE = re.compile(r'```bash\n(.*?)```', re.S)
CAPTURE = re.compile(r'\$\(\s*git\b|`\s*git\b')

SUBCOMMAND = 'the merge-claim helper'

CLAIMING = (
    (re.compile(r'refs/claims', re.I), 'the claim ref namespace'),
    (re.compile(r'merge mutex|merge queue|merge train|merge claim', re.I), 'the merge queue'),
    (re.compile(r'\bmutex\b', re.I), 'the merge mutex'),
    (re.compile(r'merge-claim\.sh', re.I), SUBCOMMAND),
    (re.compile(r'merge-queue/queue\.py|queue_page', re.I), 'the queue page'),
)

ESCAPED = re.compile(r'forge serializes merges itself')

KEPT = (
    ('skills/autopilot/budget.md', 'budget',
     r'A pause leaves the merge queue unless an infrastructure apply has run',
     'say that a pause leaves the merge queue only while no apply has run'),
    ('skills/pause/SKILL.md', 'pause',
     r'if this run is in it and no infrastructure apply has run',
     'release the merge queue only while no apply has run'),
    ('skills/pause/SKILL.md', 'pause',
     r'After an apply, keep the mutex and the queue entry',
     'keep the mutex and the queue entry after an apply'),
    ('skills/pause/SKILL.md', 'pause',
     r"The marked holder is this run's entry.{0,60}record in the state file that the "
     r'run \*\*kept\*\* the mutex, and that `epoch`',
     'record that the run kept the mutex only where the queue shows its own entry as '
     'the holder, with the epoch that /unpause compares'),
    ('skills/pause/SKILL.md', 'pause',
     r'no row of this change request is `holding`\*\*: the run never took the mutex\. '
     r'Release its place',
     'release the place of a run that never took the mutex. a parked entry reaches '
     'the head and stops every later merge'),
    ('skills/pause/SKILL.md', 'pause',
     r'Anything else\*\*: record that the run \*\*lost\*\* the mutex after an apply, '
     r'and say so in the ping',
     'record that the run lost the mutex, rather than claim a hold it does not have'),
    ('skills/autopilot/apply.md', 'apply',
     r'comes back here after an apply, \*Leaving the merge gate\* in that file replaces '
     r'step 1',
     'send a run that comes back after an apply past step 1, which would take a new '
     'place without a word'),
    ('skills/autopilot/apply.md', 'apply',
     r'read `merge-claim\.sh queue` again immediately before you post any apply, the '
     r'first one and each later one\.\*\* Post only where this change request is the '
     r'marked holder.{0,120}Otherwise post nothing, and stop and report',
     'read the holder again as the last step before each apply comment, and stop and '
     'report when it is lost. the base check and the CI wait can outlast the entry'),
    ('skills/unpause/SKILL.md', 'unpause',
     r'kept the mutex after an apply, the queue must still mark this change request '
     r'as the holder, with the recorded `epoch`\.\*\* When it does not, or when the '
     r'file says that the run lost the mutex, stop and report',
     'check that a run which kept the mutex still holds the same entry before it goes '
     'on, and stop and report when it does not'),
    ('skills/unpause/SKILL.md', 'unpause',
     r'The change request merged\*\*: run `merge-claim\.sh release`',
     'release a kept mutex when the change merged during the pause, before the state '
     'file that records it is archived'),
    ('skills/unpause/SKILL.md', 'unpause',
     r'closed without a merge\*\*: do the same\. Then report each applied directory',
     'release a kept mutex when the change was closed during the pause, and report '
     'the infrastructure that no merged code describes'),
    ('skills/unpause/SKILL.md', 'unpause',
     r'still open\*\*: release nothing',
     'keep the mutex of a superseded run whose change request is still open'),
    ('skills/unpause/SKILL.md', 'unpause',
     r'A run that kept the mutex after an apply re-joins nothing',
     'say that a run which kept the mutex does not join the queue again'),
)

STEP_ITEM = re.compile(r'Step\s+9\s*,?\s*item\s+[0-9]+', re.I)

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

  the base check is owed by every profile. the CLAIM half is owed only by a
  profile whose own merge_claim_label is non-empty, and the profiles are
  split on that value below.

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

  and it spawns that agent only when the overlap needs reading. measured on
  one run: two agents, 340k subagent tokens, both "no interaction defect
  found", while merge-tree, the watcher and the suite on the merged tree did
  the real work - and the second round's only shared file was CLAUDE.md. so
  the section must name prose as an ALLOWLIST and every other path as code,
  SKILL.md included, because a default the other way lets a skill file pass
  as documentation. it must skip only when all four conditions hold, and two
  of them are the ones a later edit would drop: an empty intersection does
  not earn the skip on its own, because that is the different-files row the
  step exists for and the symbol grep answers it; and the suite must be green
  on the merged tree, because checkers pin prose and the suite is what runs
  them. a suite that cannot run is not green. a side adding a test, checker or
  CI file forces the agent only when the other side's commits touch any path
  outside the prose allowlist - named that way rather than as "change code",
  which left the reader to decide what code is.

  it scopes the sibling side to the commits the count reports, with the merge
  base read fresh, and records the base tip a round covered as "through <base
  tip sha>" on the basecheck note. a pasted earlier merge base recounts
  commits already covered and pays an agent for them again.

  and it names no repository-specific path. this step runs on every
  repository autopilot drives, so it says "the repository's own test command"
  and never tests/run-all.sh or profiles/check-transform.py. Demeter folds the
  drift check into its suite through tests/check-profile-transform.sh
  instead.

  it routes a finding through the review path rather than straight to a fix,
  because a change made at the merge boundary is a change nobody reviewed.

  one sentence of the section is owed only by a profile that takes claims: a
  merging run reads again under the claim. a profile that takes none has no
  claim to read under.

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
  that ordering is asserted by line number rather than by prose, and in every
  profile.

  the base check and the merge bullets are in merge.md. the claim section is in
  merge-queue.md, which only a profile that takes claims ships. merge.md points
  at it after the flag check and before "Merge it", and that order is asserted
  too, so a held run takes no claim and a merging run reads the claim first.

what the merge section owes, in every profile

  any forge can refuse to arm auto-merge, so these three are asserted whatever
  merge_claim_label says. the mutex bullet in the same section is owed only by a
  profile that takes claims.

  it says a refused ARMING is not a refused merge. arming happens one call
  earlier, and the section's only other failure clause is about the merge call.

  it says the fallback is the direct merge, never a retry. the refusal is a
  repository setting rather than a transient state, so a retry waits forever.

  it says falling back relaxes no gate. the forge re-checks its own conditions
  when auto-merge fires, a direct merge has no such re-check, and the late verdict
  read is what substitutes for it. require_human_approval cannot carry that
  assertion, being prose the section already holds for its own reason.

  it says to name the commit in every merge call, an arming included.
  tests/check-merge-head.py proves that the helpers send the SHA, and cannot see
  which SHA a run is told to give. so the command that reads it is asserted here,
  `git rev-parse HEAD`, and so is the sentence that forbids the head the forge
  reports: that one would pass the forge's own comparison every time.

  it sends another head back to Step 5, from a refused call and from the last
  status read alike, and says what the new head owes: a review by the run itself
  of every adopted commit, and a new apply where an apply ran.

  it keeps STATUS lines in the watch while auto-merge is armed, because the forge
  compares the SHA only at the arming and that line is what names a later head.

what the claim section owes, in a profile that takes claims

  the auto-merge branch for a run holding the mutex is asserted in the MERGE
  section rather than in the claim section, because that is where the three
  branches live: a heading was inserted between them so the work copies, which
  carry the merge prose and none of the claim prose, have somewhere to keep it.
  an assertion pointed at the claim slice passed the whole bullet by.

  it reads merge_claim_label from skill-env.sh and treats EMPTY as "this forge
  serializes merges itself", never as a missing capability to work around. that
  is the empty-value rule the skills already follow, and it is what lets one
  prose path serve a forge with merge trains and a forge with none. the value
  now names a git ref namespace rather than a forge label, and the key keeps its
  name because it is the seam the empty case turns on.

  it names no forge-label subcommand. the mechanism is git refs in
  merge-claim.sh, which needs no forge API at all, so a label subcommand named
  here would be a regression to the design this replaced - and this file is
  transform-enforced across profiles while the transform rewrites forge
  vocabulary only, so such a name would arrive unchanged on a helper that never
  carried it.

  THE LEASE IS THE SHARPEST ASSERTION, and it is the one a reviewer would read
  as a harmless simplification. a ref push with an empty --force-with-lease
  means "this ref must not exist" and the server answers it atomically; a PLAIN
  push to the same ref is not a mutex, because a contender whose sha DESCENDS
  from the holder's takes it by fast-forward and the push returns 0. measured
  against the live forge before this shipped. so the section must say that a
  plain push is not a mutex AND name the fast-forward, in that order, because
  the second half without the first reads as trivia and the first without the
  second gives the next reader nothing to check.

  it keeps the measured index lag as a figure, as the reason the label was
  replaced rather than fixed. the filtered issue index lagged a write by 1.3,
  2.7 and 6.4 seconds and reported a RELEASED label for a further 1.9 to 3.0, so
  reading the claim free against one already taken was ordinary; two runs held
  it at once and one squash-merged onto a tree its pipeline never evaluated.
  "seconds rather than milliseconds" with no reading behind it is the same
  unearned assessment in a smaller font.

  it separates joining the queue from taking the mutex, and says a run joins
  ONLY once it is ready to merge. that is what keeps a change request still
  under review out of the queue, so a slow one cannot block a ready one - the
  head-of-line blocking a queue introduces and a bare lock could not. the
  corollary is asserted too: leaving the merge gate RELEASES both and re-joining
  goes to the BACK, which is also the fix for the hazard that was flagged and
  never ticketed, where a routed finding held the claim through a whole review
  round.

  it says the position only ever improves, with the measured starvation beside
  it. a label carried no order, so arrival time did not matter: one ready change
  request waited roughly 40 minutes behind five successive holders, handed from
  one run to the next with no gap a 60-second poll could observe, and others
  waited 52, 88, 89, 106 and 116 minutes against a pipeline of about two. an
  ordering claim with no measurement behind it is the thing this file exists to
  refuse.

  it says this run's own holding comes from the WRITE and not from a listing.
  acquire exits 0 only when the holder ref was created by this call, so nothing
  is read back for it - which is the second thing the label could not do, having
  had to read itself back off the change request to answer at all.

  it says exclusivity is STRUCTURAL rather than something to confirm. one fixed
  ref name cannot be held twice, where a label could only answer "do I still
  carry it" - satisfied for EVERY holder in a tie, which is why both runs
  confirmed and both merged. step 5 still re-reads the holding before the merge,
  because the wait in front of it is long enough for another run to have pruned
  the holder as orphaned.

  it keeps the three-hour TTL and the liveness residual. the hold spans a base
  check, a merge, a push and a whole pipeline, so the threshold must exceed the
  longest legitimate hold; and an entry says when it was taken and never that
  its holder is alive. prune must refuse age ALONE where the change request is
  still live, and must prune whatever the age where that change request reads
  merged or closed - a strong signal rather than a guess, and the case that used
  to stall every later merge for the full three hours.

  it says the release is safe to call twice, and is called on the way out of a
  failure as well as on success, or the next run waits on a mutex nobody holds.
  the failure half holds only while no apply has run. a change that has merged
  always releases, an apply and a failed branch delete included: the failure
  rule alone read as a reason to keep the mutex after the merge.

  it says step 2 redoes the READ and pays the agent only for commits no
  earlier round covered, and that a zero count leaves a done basecheck done.
  the sentence it replaced said to re-do the check even if the early read
  already answered, which is how a run paid a fresh agent per queue re-entry,
  so that sentence is refused outright.

  it releases the queue on every route back to review only while no
  infrastructure apply has run, and on NO route after one. both halves are
  asserted: the second alone stops the queue behind a change still under review,
  and the first alone lets another run land between this run's apply and its
  merge. the exception once named a head that moved and no other route, so a
  blocking verdict, a base-check finding and a pause each gave the mutex up with
  the infrastructure already moved. the release is also told to a run by the
  base-check section of merge.md, by budget.md, by pause and by unpause, so each
  of those owes the exception in its own words. the hold ends when the change
  merges or is closed, and unpause owes that for a change that did either while
  the run was parked. an apply from before the last push still holds the mutex:
  apply.md says that it does not count, which is about the merge and not the hold.

  it identifies the hold by the epoch of the queue entry, recorded on the claim
  item. measured: an entry taken after a prune can carry the same change request
  number and the same sha, so neither shows that the mutex was lost in between.
  the way back, the read before each apply comment, pause and unpause all compare
  that epoch, and each stops and reports when it does not match. a run whose
  claim is not done never took the mutex, so the way back takes step 1 for it.

  it says a green pipeline is not consent. step 3's push re-triggers the
  reviewer, so a blocking verdict can arrive while every check is green.

  it says not to name a destination for that verdict, and leaves the route to the
  blocking-verdict section of merge.md. a verdict that assessed nothing has no
  finding for fix-feedback to work, so a fixed route to Step 6 is wrong for it.

  it says the merge is DIRECT where the mutex was taken. the infrastructure
  bullet above says "merge directly" for its own unrelated reason, so that
  phrase is matched as the claim's own bullet rather than bare.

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
    "push"                appears many times in the claim slice on its own, so
                          the zero case is pinned as "nothing to push"

  every slice stops at the next heading of any level. the claim slice is
  therefore the one section in merge-queue.md, and it holds none of the merge
  bullets, which have a slice of their own in merge.md. a pattern still
  competes with the rest of the prose in its own section.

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

what a profile that takes no claims owes instead

  its merge_claim_label is empty, which says its forge serializes merges itself,
  so the whole claim mechanism is prose it must NOT carry: an instruction to a
  run on a forge with merge trains to take a second mutex is two mechanisms for
  one property, and the user said so in those words. the section must be absent
  and so must every mention of the ref namespace, the queue, a merge-claim
  subcommand and the queue page.

  the sweep reads FENCED lines as well as prose, which is the opposite policy
  to the slice boundaries above and deliberate. a mask is right for a PRESENCE
  slice, where a fenced quotation of an anchor is a false second anchor; it is
  wrong for an ABSENCE sweep, where a fenced recipe is the strongest form of
  the thing that must not be there. a reader on a forge with merge trains who
  finds a pasteable `merge-claim.sh acquire` block runs it, and the surrounding
  prose it was quoted from is beside the point. measured: with the mask in
  place a fence planted in a work copy holding that command and a push to
  refs/claims survived the whole sweep. check-merge-queue.py's check_prose
  masks nothing and caught a queue.py line in exactly such a fence, so the
  asymmetry between the siblings was this file's defect rather than its policy.

  the absence is checked in every .md file of autopilot AND of its two siblings,
  pause and unpause, because the defect that made this necessary was in unpause. the
  bullet voiding a resumed run's base check justified itself with "under a mutex
  this run released" and sent the reader to "autopilot Step 9, item 2" - a
  numbered item that exists only inside the wrapped section, so on a work copy
  it pointed at nothing while still reading as an instruction. a check that only
  read autopilot could not see it.

  "mutex" is matched BARE and "holder" and "claim" are not, and that split is
  measured rather than judged. the measurement is a whole-word, CASE-INSENSITIVE
  count over the six work copies - autopilot, pause and unpause in each profile
  with no label - and it reads: "mutex" zero times, "holder" twice, in one
  sentence about usage.lock's dead holder that both copies carry, and "claim"
  thirty times, among them ordinary English ("an answer is a claim"), the
  --claim flag and the run checklist's own claim@N item. the defect said "under a
  mutex this run released", which the merge-queue pattern misses because it
  requires the word merge beside it - found by a mutation that restored the old
  bullet and saw only one of the two assertions fire.

  every CLAIMING pattern carries re.I, and the count above is the reason the
  split survives it: each of the three words scores the same either way, so
  matching "mutex" bare costs nothing extra while "holder" and "claim" stay as
  unusable as they were. ESCAPED is deliberately left case-sensitive, that one
  being an ALLOWANCE rather than a prohibition, and re.I on an allowance widens
  what gets through. case was the larger hole. the patterns shipped
  case-sensitive, so a capitalised mention - "Merge queue claims must be
  released before parking the run.", or the defect's own phrase with one capital
  letter, "under a Mutex this run released" - walked through every assertion
  here, and sentence-initial is the normal shape for the prose this sweep exists
  to refuse. found by a mutation that appended that first sentence to a work
  copy and watched the tree stay green. this is also the limit of what the count
  can say: it measures the words these patterns were given, so a mention that
  uses none of them is outside the sweep rather than absent from the copies.

  and a step-and-item reference is refused outright in a profile with no label,
  which is the NARROW form of "no reference may resolve only into wrapped text".
  the general form was attempted and abandoned on measurement: resolving every
  cross-reference needs a model of which skill owns which step, and a sweep
  built on one produced twenty false positives from ordinary cross-skill
  references (`changes-description` Step 1a, `Step 3b.1`) plus five more from a
  differ attributing lines present in both copies. an italic-phrase resolver was
  pure noise, since italics mark emphasis far more often than a heading. the
  narrow rule has no false positives, covers the shape the defect actually took,
  and the positive half - reference the subsection by NAME - is carried in the
  bullet's own prose rather than asserted, because a checker cannot tell a good
  name from a bad one.

  the absence is asserted rather than assumed because deleting prose from three
  copies is a saving that regresses silently: the home copy carries all of it
  inside profile-only sections, and the natural repair for any later drift
  report is to paste the passage back into the copy that is missing it. nothing
  else would object - check-transform.py strips the home sections before
  comparing, so a work copy that GAINED the passage is drift it reports, while a
  work copy that gained it inside a home-tagged section of its own is drift of a
  kind that reads like a fix.

  one shape is allowed through, and as a PROPERTY rather than a sentence: a line
  may name merge-claim.sh when that same line also names the forge that
  serializes merges itself, which is the escape clause the cross-repo stage
  bullet carries. that bullet is about scoping every per-repository read to its
  stage's path, and it tells a run on such a forge to tick the claim skipped. a
  line naming the mechanism with no escape clause on it is reported, so the
  allowance cannot widen into the passage itself.

  the helper is matched BARE rather than by its subcommands, and that correction
  came out of a mutation test. the pattern was merge-claim.sh followed by one of
  enqueue/acquire/release/prune/queue, which the one line the allowance exists
  for does not match - it says "Run merge-claim.sh from that stage's path". so
  deleting the escape clause changed nothing, the allowance was unreachable, and
  the only mention left in a work copy was outside the check entirely. a
  mutation that passes is the only thing that finds that.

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
  profile_discovery.discover("skills", "scripts") answers it, and WHICH HALF a
  profile owes is derived too, from profile_discovery.merge_claim_label reading
  that profile's own seam. check-profile-literals.py forbids naming a profile
  here, and a hand-split list is the roster defect this repo has replaced twice.
  an unreadable label is reported rather than silently choosing a half. BOTH are named
  because this checker asserts about the autopilot skill AND about
  scripts/skill-env.sh, so discovering on skills alone would admit a profile
  owning skills without scripts and then die on a path that is not there. zero
  discovered profiles is an error, that being the state in which every
  assertion above would pass vacuously.

  zero LABELLED profiles is an error for the same reason, and it is the state a
  broken seam actually produces: the profile list stays full, so the count above
  is not zero, every profile takes the absence branch, and the claim half - the
  claim section, the mutex bullet, the order of the pointer - is simply never
  reached. on this tree it fails anyway, because the home copy's own prose then
  trips the absence sweep, but that is the sweep catching it rather than this
  checker noticing it ran half of itself, and the indirect signal names the
  wrong property. check-merge-queue.py already carries this guard; the asymmetry
  was the defect.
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


def check_base_section(problems, label, lines, start, claimed):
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
    if claimed:
        want(problems, label, 'base-check', section,
             r'reads again underneath it|reads again under the claim',
             'say that a merging run reads again under the claim, since this early read '
             'runs before the claim is held and can be overtaken')
        want(problems, label, 'base-check', section,
             r'holds the merge queue and no infrastructure apply has run, release it first',
             'release the queue for a finding only while no infrastructure apply has '
             'run. a run that follows this section reads the release here, not in '
             'merge-queue.md')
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
    want(problems, label, 'base-check', section,
         r'Prose is an allowlist\*\*.{0,200}`AGENTS\.md`.{0,40}`CLAUDE\.md`.{0,40}`docs/`',
         'name prose as an allowlist of README, CHANGELOG, AGENTS.md, CLAUDE.md and '
         'docs/. a default the other way lets any unlisted file pass as documentation')
    want(problems, label, 'base-check', section,
         r'Every other path is code\*\*, a `SKILL\.md`',
         'say every other path is code, SKILL.md named first. a skill file is '
         'instructions a run executes, and its .md suffix is what would pass it as prose')
    want(problems, label, 'base-check', section,
         r'Skip the agent only when all four hold',
         'gate the agent on a stated set of conditions rather than spawning it '
         'unconditionally, which cost two agents and 340k tokens on one run for '
         'two "nothing found" answers')
    want(problems, label, 'base-check', section,
         r'the suite is green on the merged tree',
         'make a green suite on the merged tree a condition of the skip. checkers pin '
         'prose, so a prose-only overlap is evidence of nothing until the suite has run')
    want(problems, label, 'base-check', section,
         r'No shared path does not earn the skip on its own',
         'say an empty intersection does not earn the skip by itself. that is the '
         'different-files row the step exists for, and the symbol grep answers it')
    want(problems, label, 'base-check', section,
         r"adds a test, checker or CI file while the other side's commits touch any "
         r"path outside the prose allowlist",
         'force the agent when a side adds a test, checker or CI file and the other '
         "side's commits touch any path outside the prose allowlist. \"change code\" "
         'left an agent to decide what code is, and the allowlist already answers it')
    want(problems, label, 'base-check', section,
         r'A suite that cannot run here is not green',
         'say a suite that cannot run is not green, so the skip is never earned by a '
         'check that did not happen')
    want(problems, label, 'base-check', section,
         r'basecheck=done:prose-only overlap, suite green, no agent; through <base tip sha>',
         'record a skipped agent with the base tip that round covered, which is what '
         'lets a queue re-entry tell a covered pair from new commits')
    want(problems, label, 'base-check', section,
         r'basecheck=done:<verdict>; through <base tip sha>',
         "record the agent's answer with the base tip it covered, in the same form")
    want(problems, label, 'base-check', section,
         r'never paste one from an earlier round',
         'require the merge base to be read fresh every round. a pasted earlier SHA '
         'recounts commits already covered and pays an agent for them again')
    for path in ('tests/run-all.sh', 'profiles/check-transform.py'):
        if path in section:
            problems.append(f'{label}: the base-check section names {path}. this step '
                            f'runs on every repository autopilot drives, so it names '
                            f"the repository's own test command instead")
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
         'read the claim seam out of the per-machine config')
    want(problems, label, 'claim', section, r'\bempty\b',
         'say what an empty value means')
    want(problems, label, 'claim', section,
         r'serializes merges itself|serialises merges itself',
         'treat an empty value as the forge doing this already, rather than as '
         'a capability to work around')
    want(problems, label, 'claim', section, r'ref namespace',
         'say the value names a git ref namespace, so a reader does not go '
         'looking for a forge label that no longer exists')
    want(problems, label, 'claim', section, r'merge-claim\.sh',
         'name the helper that owns the mechanism')
    want(problems, label, 'claim', section, r'\bhelp\b',
         "send the reader to the helper's own derived subcommand list")

    want(problems, label, 'claim', section,
         r'refs/claims/<ns>/q/<epoch>-<pr>',
         'name the queue ref, which is what carries the order')
    want(problems, label, 'claim', section, r'refs/claims/<ns>/holder',
         'name the holder ref, which is the mutex')
    want(problems, label, 'claim', section,
         r'one fixed name.{0,80}atomic compare-and-swap|'
         r'atomic compare-and-swap',
         'say the holder ref is an atomic compare-and-swap, which is the whole '
         'reason this is a ref rather than a label')

    want(problems, label, 'claim', section,
         r'plain push is not a mutex.{0,400}fast-forward',
         'say that a plain push is NOT a mutex and name the fast-forward, in '
         'that order. a contender whose sha descends from the holder\'s takes '
         'the ref by fast-forward and the push returns 0 - measured against the '
         'live forge - so a lease-less version passes every other assertion '
         'here and is not a mutex at all. the second half without the first '
         'reads as trivia; the first without the second leaves the next reader '
         'nothing to check')
    want(problems, label, 'claim', section, r'--force-with-lease',
         'name the flag that refuses the fast-forward, so there is a spelling '
         'to grep for')

    want(problems, label, 'claim', section,
         r'1\.3, 2\.7 and 6\.4 seconds',
         'carry the measured index lag as a figure, which is the reason the '
         'label was replaced rather than fixed. "seconds rather than '
         'milliseconds" with no reading behind it is the same unearned '
         'assessment in a smaller font')
    want(problems, label, 'claim', section,
         r'ls-remote is not an index|`git ls-remote` is not an index',
         'say the replacement read is not an index, which is the property the '
         'lag figure is contrasted against')

    want(problems, label, 'claim', section,
         r'joins only once it is ready to merge|'
         r'run joins only once it is ready',
         'say a run joins the queue ONLY once it is ready to merge. that is '
         'what keeps a change request still under review out of the queue, and '
         'without it the queue introduces head-of-line blocking that the lock '
         'it replaces did not have')
    want(problems, label, 'claim', section,
         r'[Ll]eaving the merge gate releases both',
         'say that leaving the merge gate releases both the entry and the '
         'mutex. this is the fix for the hazard that was flagged and never '
         'ticketed, where a routed finding held the claim through a whole '
         'review round')
    want(problems, label, 'claim', section, r'back of the queue|at the back',
         'say that re-joining goes to the BACK. keeping the old place is '
         'exactly the head-of-line block the release exists to prevent')
    want(problems, label, 'claim', section, r'head-of-line blocking',
         'name head-of-line blocking as the reason, since a release with no '
         'reason attached is what a later reader deletes as redundant')

    want(problems, label, 'claim', section,
         r'position only ever improves',
         'say the position only ever improves, which is the ordering property a '
         'label could not provide at all')
    want(problems, label, 'claim', section,
         r'40 minutes behind five successive holders',
         'carry the measured starvation beside the ordering claim. an ordering '
         'claim with no measurement behind it is the thing this file refuses')

    want(problems, label, 'claim', section,
         r'the write is the answer',
         "say this run's own holding comes from the write rather than from a "
         'listing. acquire exits 0 only when this call created the ref, so '
         'nothing is read back for it - the second thing the label could not do')
    want(problems, label, 'claim', section,
         r'[Ee]xclusivity is structural',
         'say exclusivity is structural rather than something to confirm. one '
         'fixed ref name cannot be held twice, where "do I still carry it" is '
         'satisfied for EVERY holder in a tie - which is why both runs '
         'confirmed and both merged')
    want(problems, label, 'claim', section,
         r'[Rr]e-read the holding',
         'require the holding to be re-read before the merge call, since the '
         'wait in front of it is long enough for another run to have pruned the '
         'holder as orphaned')

    want(problems, label, 'claim', section, r'three hours',
         'name the TTL, which has to exceed the longest legitimate hold')
    want(problems, label, 'claim', section,
         r'[Nn]ever prune on age alone',
         'refuse to prune on age alone where the change request is still live, '
         'since the age is not evidence the holder is dead')
    want(problems, label, 'claim', section,
         r'reads merged or closed, prune it whatever its age',
         'prune a holder whose change request reads merged or closed whatever '
         'its age. that is a strong signal rather than a guess, and it is the '
         'case that used to stall every later merge for the full three hours')
    want(problems, label, 'claim', section,
         r'never that its holder is alive',
         'state the liveness residual. an entry says when it was taken and '
         'never that its holder is alive, and the ordering closes the '
         'simultaneous case and not that one')

    want(problems, label, 'claim', section,
         r'releasing twice is safe',
         'say the release is safe to call twice, which is what makes a '
         'defensive release on a failure path correct rather than a risk')
    want(problems, label, 'claim', section,
         r'release on the way out of a failure too while no apply has run',
         'release on the way out of a failure too while no apply has run, in those '
         'words. a failed apply can leave part of the infrastructure moved')
    want(problems, label, 'claim', section,
         r'Once the change has merged, always release\*\*: after an apply, after a '
         r'branch delete that failed',
         'release a merged change always, after an apply and after a failed branch '
         'delete too. the failure rule stops at the merge, and nothing else frees it')
    want(problems, label, 'claim', section,
         r'Tick `claim=done:entry <epoch>`, with the `epoch` that `enqueue` printed',
         'record the epoch of the queue entry on the claim item. it is the only field '
         'that tells this entry from one taken after a prune')
    want(problems, label, 'claim', section,
         r"`epoch` in the `claim` note is the identity of the entry.{0,200}The marked "
         r"holder\*\*.{0,60}is the row.{0,60}`holding` true, this change request's "
         r"number and that `epoch`",
         'define the marked holder by the holding flag, the number and the epoch. a '
         'replacement entry passes a check on the number alone')

    want(problems, label, 'claim', section,
         r'the claim is a label none of its four sources reports|'
         r'the queue is a ref none of its four sources reports',
         "say the claim item is outside reconcile's derived items, so the "
         'blocker a waiting run writes survives every poll instead of being '
         'replaced by "nothing; the gates are clear"')
    want(problems, label, 'claim', section,
         r'ticking it in flight relaxes nothing',
         'say that ticking the claim item in flight relaxes no gate. it is '
         'outside the base-check gate so the run can report the wait, and '
         'merge, apply and ready stay refused until basecheck clears')
    want(problems, label, 'claim', section, r'seeded by `--claim`',
         'name the flag that seeds the item, since an item nothing seeds is the '
         'defect a sibling bullet already records')

    want(problems, label, 'claim', section,
         r'that merge and its push have already happened',
         'say in step 3 that a finding routed by step 2 already took this merge '
         'and its push. without it the two sections disagree about who pushes, '
         'and the reader most likely to look here is one that has just routed a '
         'finding')
    want(problems, label, 'claim', section, r'nothing to push',
         'name the zero case in step 3 as "nothing to push" - "push" alone '
         'appears several times in this slice')
    want(problems, label, 'claim', section,
         r'pay the agent only for commits no earlier round covered',
         'say step 2 redoes the read and pays the agent only for commits no earlier '
         'round covered, so a queue re-entry over the same pair spawns nothing')
    want(problems, label, 'claim', section,
         r'leaves a `done` item `done`',
         'say a zero count under the claim leaves a done basecheck done, keeping the '
         'note that records which base tip was covered')
    if re.search(r're-do it here even if the early read already answered',
                 flat(section), re.I):
        problems.append(f'{label}: step 2 still says to re-do the check even if the '
                        f'early read already answered. that is how a run paid a fresh '
                        f'agent per queue re-entry for the same pair of sides')
    want(problems, label, 'claim', section,
         r'verdict read is owed on every path',
         'say the verdict read is owed on every path through the sequence, a '
         'zero count included, since a reviewer can report whether or not '
         'anything was pushed')
    want(problems, label, 'claim', section,
         r'a green pipeline is not consent',
         "say a green pipeline is not consent. step 3's push re-triggers the "
         'reviewer, so a run that stops waiting at green can merge over a '
         'blocking verdict')
    want(problems, label, 'claim', section,
         r'Do not name a destination here',
         'say "Do not name a destination here" about a blocking verdict. one '
         'that assessed nothing has no finding for Step 6 branch 1, so a fixed '
         'route sends it to the wrong place')
    want(problems, label, 'claim', section,
         r'Leaving the merge gate releases both while no infrastructure apply has run',
         'release the queue on a route back to review only while no infrastructure '
         'apply has run. before an apply, holding the mutex through a review round '
         'stops every ready change request behind it')
    want(problems, label, 'claim', section,
         r'After an apply, no route releases the mutex',
         'say "After an apply, no route releases the mutex". the infrastructure has '
         'moved and the code has not, so a release lets another run apply or merge '
         'in between and undo it')
    want(problems, label, 'claim', section,
         r'Keep the mutex and the queue entry on every route above, and on a stop or a '
         r'failure too, until the change merges or is closed',
         'keep the mutex and the queue entry on every route, a stop and a failure '
         'included. an exception for one named route is how the other three released')
    want(problems, label, 'claim', section,
         r"This change request's own apply has run from the moment its comment is posted",
         'say that its own apply has run from the moment its comment is posted. a run '
         'that leaves while the apply is running would release under it otherwise')
    want(problems, label, 'claim', section,
         r'So does one from before the last push, which Step 8 no longer accepts',
         'say that an apply from before the last push still holds the mutex. apply.md '
         'says that such an apply does not count, which reads as leave to release')
    want(problems, label, 'claim', section,
         r'On the way back, do not repeat step 1 where `claim` is `done`.{0,120}only '
         r'where this change request is still the marked holder\. Otherwise stop and '
         r'report',
         'say that a run which kept the mutex reads the queue on the way back and does '
         'not repeat step 1. after a prune, enqueue and acquire both succeed and hide '
         'that another run could apply in between')
    want(problems, label, 'claim', section,
         r'Where `claim` is not `done` and no row of this change request is `holding`, '
         r'this run never took the mutex.{0,200}works step 1 on the way back',
         'send a run that never took the mutex through step 1. the rule above strands '
         'it, because it can never read as the holder')
    want(problems, label, 'claim', section,
         r'closed without a merge ends the hold\*\*: release, and report',
         'end the hold when the change request is closed without a merge, and report '
         'the infrastructure that no merged code describes')


    for name in ('pr-label-add', 'pr-label-remove', 'pr-label-check',
                 'prs-with-label'):
        if name in section:
            problems.append(
                f'{label}: the claim section names the forge-label subcommand '
                f'{name}. the mechanism is git refs in merge-claim.sh and needs '
                f'no forge API, so this is a regression to the eventually-'
                f'consistent design that let two runs merge at once')
    return 1


def check_kept(problems, profile, base):
    texts = {}
    for path, what, pattern, why in KEPT:
        label = f'{profile}/{path}'
        if path not in texts:
            lines = read_lines(problems, label, os.path.join(base, path))
            texts[path] = None if lines is None else '\n'.join(lines)
        if texts[path] is not None:
            want(problems, label, what, texts[path], pattern, why)
    return len(texts)


def check_merge_section(problems, label, lines, claimed):
    start = find_one(problems, label, '"Merge it, once every gate is clear" '
                     'heading(s)', lines, MERGE_START)
    if start is None:
        return 0
    section = slice_from(problems, label, 'merge', lines, start, [HEADING])
    if section is None:
        return 0
    want(problems, label, 'merge', section,
         r'A refused arming is not a refused merge',
         'say a refused auto-merge arming is not a refused merge. they are separate '
         'calls with different recoveries, and the other failure clause here is '
         'about the merge call')
    want(problems, label, 'merge', section,
         r'the fallback is the direct merge, never a retry',
         'say the fallback is the direct merge, never a retry. the refusal is a '
         'repository setting, so a run that retries waits forever')
    want(problems, label, 'merge', section,
         r'Falling back to the direct merge does not relax any gate',
         'say falling back to the direct merge does not relax any gate. a direct '
         'merge has no re-check by the forge, so the late verdict read has to '
         'stand in for it')
    want(problems, label, 'merge', section,
         r'Name the commit in every merge call, an arming included',
         'say to name the commit in every merge call, an arming included. a call '
         'with no expected head merges whatever the forge holds when it arrives')
    want(problems, label, 'merge', section,
         r'Read the SHA in its own call.{0,60}```bash git rev-parse HEAD ```',
         'give `git rev-parse HEAD` as the command that reads the SHA to name. the '
         'local branch tip is the commit that the run pushed and watched')
    want(problems, label, 'merge', section,
         r'Never name a head because the forge reports it',
         'forbid naming the head that the forge reports. the forge would compare it '
         'with its own answer, so an unchecked commit passes every time')
    want(problems, label, 'merge', section,
         r'Another head goes back to Step 5\*\*, whether the forge refused the call for '
         r'it or the last status read already shows it',
         'send another head back to Step 5, from a refused call and from the last '
         "status read alike. a retry with the forge's own SHA merges the commit that "
         'nobody checked')
    want(problems, label, 'merge', section,
         r'Review every adopted commit yourself',
         'say to review every adopted commit yourself. the one swarm ran before it, '
         'and a reviewer that declines a change for its size never reads it')
    want(problems, label, 'merge', section,
         r'An apply noted before does not count for the new head',
         'say an apply noted before does not count for the new head, whose plan can '
         'differ from the one that was applied')
    want(problems, label, 'merge', section,
         r'arm the watch again with `STATUS` in the `Monitor` filter',
         'keep STATUS lines in the watch while auto-merge is armed. that line names '
         'the head, and the suggested filter drops it')
    if claimed:
        want(problems, label, 'merge', section,
             r'[Ww]here the merge mutex was taken\*\*: merge \*\*directly\*\*',
             'say the merge is direct where the mutex was taken, as its own bullet. '
             'the infrastructure bullet above says "merge directly" for its own '
             'unrelated reason, so a bare search for that phrase passes with this '
             'bullet deleted. it sits in the merge section rather than the claim '
             'section, which is where the auto-merge branches are')
    return 1


def check_no_claim(problems, label, lines):
    heads = [i for i, line in enumerate(lines) if CLAIM_START.match(line)]
    if heads:
        problems.append(
            f'{label}: merge_claim_label is empty here, so this forge serializes '
            f'merges itself, yet the "Serialize the merge" section is present at '
            f'line(s) {", ".join(str(i + 1) for i in heads)} - two mechanisms for '
            f'one property')
    for index, line in enumerate(lines):
        for pattern, what in CLAIMING:
            if not pattern.search(line):
                continue
            if what is SUBCOMMAND and ESCAPED.search(line):
                continue
            problems.append(
                f'{label}:{index + 1}: merge_claim_label is empty here, so this '
                f'profile takes no claims, yet the line names {what} with no '
                f'escape clause beside it: {line.strip()[:120]}')
        if STEP_ITEM.search(line):
            problems.append(
                f'{label}:{index + 1}: merge_claim_label is empty here, so Step 9 '
                f'has no numbered claim sequence to point at, yet the line sends '
                f'the reader to a step-and-item number: {line.strip()[:120]}. '
                f'name the subsection instead')
    return 1


def check_order(problems, label, lines, base_at, claimed):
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
    if not claimed:
        return
    pointer_at = find_one(problems, label, 'pointer(s) to merge-queue.md', lines, POINTER)
    merge_at = find_one(problems, label, '"Merge it, once every gate is clear" heading(s)',
                        lines, MERGE_START)
    if pointer_at is None or merge_at is None:
        return
    if pointer_at < flag[0]:
        problems.append(
            f'{label}: the pointer to merge-queue.md sits before the --merge false '
            f'exit, so a held run would take a merge claim it never releases')
    if pointer_at > merge_at:
        problems.append(
            f'{label}: the pointer to merge-queue.md sits after "Merge it", so a run '
            f'merges before it reads that the merge is serialized')


def check_seam(problems, profile, claimed):
    label = f'{profile}/scripts/skill-env.sh'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts',
                        'skill-env.sh')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0
    forge = [line for line in lines if re.match(r'\s*"forge"\s*:', line)]
    if len(forge) != 1:
        problems.append(f'{label}: {len(forge)} forge defaults; expected exactly 1')
        return 0
    github = '"github"' in forge[0]
    if github and not claimed:
        problems.append(
            f'{label}: forge is github and merge_claim_label is empty, so nothing '
            f'serializes the merge there - an empty value means parallel runs land '
            f'on bases their pipelines never evaluated. a forge-native merge queue '
            f'is not the alternative: this key is machine-wide rather than '
            f'per-repository, and the private repositories this machine drives are '
            f'on a plan that has no merge queue, so emptying it here would uncover '
            f'every one of them')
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
    claiming = []
    for profile in profiles:
        base = os.path.join(REPO, 'profiles', profile, '.claude')
        try:
            claimed = bool(merge_claim_label(profile))
        except ValueError as error:
            problems.append(f'{error}, so which half this profile owes cannot be '
                            f'derived')
            continue
        checked += check_seam(problems, profile, claimed)
        label = f'{profile}/{MERGE}'
        lines = read_lines(problems, label, os.path.join(base, MERGE))
        if lines is not None:
            checked += check_merge_section(problems, label, lines, claimed)
            base_at = find_one(problems, label, '"Account for what landed on the base" '
                               'heading(s)', lines, BASE_START)
            if base_at is not None:
                checked += check_base_section(problems, label, lines, base_at, claimed)
                check_order(problems, label, lines, base_at, claimed)
        if not claimed:
            for skill in SWEPT:
                paths = sorted(glob.glob(os.path.join(base, 'skills', skill, '*.md')))
                if not paths:
                    problems.append(f'{profile}/skills/{skill}: no .md file to sweep')
                    continue
                for path in paths:
                    kin = f'{profile}/{os.path.relpath(path, base)}'
                    kin_lines = read_lines(problems, kin, path)
                    if kin_lines is not None:
                        checked += check_no_claim(problems, kin, kin_lines)
            continue
        claiming.append(profile)
        checked += check_kept(problems, profile, base)
        queue_label = f'{profile}/{QUEUE}'
        queue = read_lines(problems, queue_label, os.path.join(base, QUEUE))
        if queue is None:
            continue
        claim_at = find_one(problems, queue_label, '"Serialize the merge" heading(s)',
                            queue, CLAIM_START)
        if claim_at is None:
            continue
        checked += check_claim_section(problems, queue_label, queue, claim_at)

    if not claiming:
        problems.append('no discovered profile carries a non-empty '
                        'merge_claim_label, so no assertion about the claim '
                        'section ran and every profile took the absence half')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    silent = [name for name in profiles if name not in claiming]
    print(f'ok: {checked} section(s) across {len(profiles)} discovered '
          f'profile(s). claims: {", ".join(claiming) if claiming else "(none)"}. '
          f'asserted to carry none: {", ".join(silent) if silent else "(none)"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
