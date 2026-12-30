# `forge-watch`

One line per change in a pull request's state, for the `Monitor` tool. Nothing else here
polls a forge: every autopilot run used to hand-roll its own loop, and OLY-35 is what that
cost.

```bash
~/.claude/tools/forge-watch/watch.sh <owner> <repo> <pr-number>
```

| Variable | Default | Meaning |
| --- | --- | --- |
| `SLEEP` | `60` | Seconds between polls. Do not go below 60 against a remote forge. |
| `MAX_POLLS` | `0` | Stop after this many polls. `0` means run until a terminal state. |
| `MAX_ERRORS` | `3` | Consecutive failed polls before giving up. |
| `FORGE_TOKEN` | `~/.claude/scripts/forge-token.py` | The reader whose `GITHUB_PERSONAL_ACCESS_TOKEN` `gh` gets as `GH_TOKEN`, when `GH_TOKEN` and `GITHUB_TOKEN` are both unset. A failed read leaves `gh` on its own login. |

## Smoke-test it before you arm anything

```bash
MAX_POLLS=1 SLEEP=0 ~/.claude/tools/forge-watch/watch.sh OlympusLaboratories Demeter 28
```

A real `STATUS` line means it works **on this machine**. Empty output or a `POLL ERROR`
means the `Monitor` you were about to arm would have waited forever. That one command is
the whole protection, and it is cheaper than every alternative — see autopilot Step 5.

## What it emits

Every line is an event, and every line is emitted **once per commit**, except `THREADS`, which
is emitted each time its count changes. A state that has not
changed is not repeated, because a monitor that reports the same thing
every 60 seconds is stopped by the harness for producing too many events.

| Line | When |
| --- | --- |
| `STATUS state=… merged=… review=… head=…` | first poll, and whenever any of those change |
| `MERGE conflicting …` | the branch conflicts with its base, so no checks can arrive |
| `MERGE behind …` | the base has moved and the forge requires an up-to-date branch |
| `REVIEW decision=…` | a review verdict exists — `APPROVED`, `CHANGES_REQUESTED` |
| `REVIEW decision=CHANGES_REQUESTED submitted before this head existed …` | the blocking verdict predates the current head, so nothing has judged it |
| `THREADS unresolved=N` | N unresolved review threads still wait for an answer; said each time N changes |
| `CHECK <name> <conclusion>` | a check reaches a terminal conclusion |
| `WAITING n of m check(s) still running` | checks exist and some are pending |
| `CHECKS none reported yet` | the head commit has no checks attached yet |
| `CHECKS held: the forge answers for head … but the local branch is at …` | the forge's head lacks the newest local commit, so no check result is reported |
| `WAITING all n registered check(s) are green …` | the first poll that finds every check green; the next one confirms it or not |
| `CHECKS all n check(s) complete and green` | every check on this commit passed, in two polls in a row |
| `CHECKS finished with failures: …` | every check finished and at least one did not pass |
| `QUEUE <url>` | `--queue` is set and this poll rewrote the merge queue page |
| `QUEUE no artifact store …` | `--queue` is set and this machine has no store; said once |
| `QUEUE ERROR …` | the page could not be written, carrying the command's stderr |
| `POLL ERROR …` | one poll failed, carrying the command's stderr |
| `TERMINAL …` | merged, closed, the poll budget ran out, or the watch gave up |

It exits `0` on a terminal state and `1` when it gave up or `gh` is absent. A suggested
`Monitor` filter:

```
grep -E --line-buffered "TERMINAL|CHECKS |MERGE |POLL ERROR|REVIEW |THREADS unresolved=[1-9]"
```

`CHECKS ` is in that filter and not optional: it is how the run hears that CI settled, now
that settling is not an exit. `MERGE ` is there for the same reason and was added in the
same change as the line itself — a new prefix the filter does not carry is a line the run
is never woken by, which is a silent regression inside a fix for a silent failure.
`tests/check-forge-watch.sh` reads the filter out of this file and requires all three.

## `--queue` keeps one shared page current, and is deliberately outside the filter

`--queue <page url>` makes every poll run `queue.py publish <owner>/<repo> --page <url>`,
which rebuilds the repository's merge queue page from the claim refs. It is here rather
than in the run that owns the change request because the queue is **shared**: a run holding
the mutex learns nothing when the run behind it joins, and a page only its own run rewrites
goes stale the moment a second run exists. A poll already happens every 60 seconds, so the
freshest writer available is this one.

The url is passed rather than resolved. `queue.py` can find the page from the repository's
README, but that is an extra API call per poll for an answer that cannot change during the
run, and the watcher is armed from outside every checkout, where nothing local knows it.

`QUEUE ` is **not** in the suggested filter, for the same reason `CHECKLIST ` is not: the
page is the deliverable, not the signal. Nothing the run must react to arrives on that
line — the page carries its own 60-second poll, so a reader with it open sees the change
without the session being woken. Waking a `Monitor` on it would spend a turn per queue
movement in other people's runs.

A page that cannot be written is reported and never fatal. `queue.py` exits `3` for "no
artifact store on this machine", which is an ordinary answer: the line is said once and
`--queue` is dropped for the rest of the watch, because the answer cannot change. Any other
non-zero exit is a `QUEUE ERROR` line through `say_once`, so a store that is down for an
hour does not emit sixty identical lines.

## Checks settling is not a terminal state

Only the request's own end states end the watch — `merged`, `closed`, the poll budget, and
`MAX_ERRORS` consecutive failed polls. Every check going green does **not**, because green
on an open pull request is the ordinary mid-run condition of one waiting on a review
verdict, a merge gate, or another push.

OLY-260 is what that cost. The watch exited the moment CI passed, and a review round is
*expected* to push again — autopilot routes every confirmed finding through `fix-feedback`
and then pushes — so `green → push → green` is the designed happy path and the watch was
guaranteed to be gone before the second push. Nothing re-armed it. One run sat for an hour
with its pull request approved, then conflicted, and nothing watching it.

Exiting bought nothing, which is the part worth understanding: the `Monitor` tool turns
**every stdout line** into an event, so the run is woken by the green line whether or not
the process then ends. Reporting and exiting were never the same action.

That made the dedup map outlive a commit for the first time, and `say_once` had to change
with it. Its key is now the head SHA plus a generation plus the text, so a check that
failed, was fixed and failed again on the new commit is reported again instead of being
swallowed as "already said". Keyed on the text alone, the watch would have stayed alive and
gone quiet — which is the one failure this tool exists to prevent, arriving by the opposite
route.

The generation is why the head alone is not enough. A job can be **re-run on an unchanged
commit** — a retried flake, or a re-requested review — and if it settles the same way, every
line about it is already in the map. So the watch tracks the head it last reported settled
for, and when that head has a pending check again it starts a new generation: a backward
transition is the honest signal that new information is coming. The end of a hold, in the next
section, is the only other trigger. The generation is also monotonic, where keying on a
fingerprint of the check set would return to a value already said and go quiet a second time.

One consequence belongs to whoever reads the checklist rather than this tool. A watch that
lives until the merge calls `run-checklist.py reconcile` every poll, and a poll that changes
nothing must not count as a write — otherwise the checklist's three-turn-end staleness gate
can never accumulate for the rest of the run. `mark_outstanding()` owns that, and preserves
the stop count and the spent hold together when nothing changed.

## A check result counts only for the commit that was pushed

A poll can run before a push lands, or before the forge shows it. The forge then answers with
the previous head, whose checks finished long ago. OLY-639 is what that cost: a run started the
watcher in the same batch as its push, and the first poll said `CHECKS all 3 check(s) complete
and green` and ticked `pipeline` while the pushed commit's checks were still queued.

So every poll reads the branch's name from the forge and compares two commits: the forge's head,
and the tip of that branch in the `--repo` checkout. While the head lacks the newest local
commit, the poll reports no check, no failure and no `MERGE` line, because all three belong to
the earlier head. It says `CHECKS held` and sends `reconcile` a count of zero checks, which keeps
`pipeline` in flight.

`git merge-base <local tip> <forge head>` has four answers:

| Answer | Meaning | The watcher |
| -- | -- | -- |
| the local tip | the head is the local tip, or is ahead of it | reports as usual |
| another commit | the head is behind the local tip, or the two diverged | holds |
| nothing, exit `1` | the two share no commit here, as after `git fetch --depth 1` | reports as usual |
| nothing, exit `128` | this checkout has never seen the head | reports as usual |

- **An unknown head is newer, not older.** A commit from a bot, a colleague or the forge's
  update button was never in this checkout. Holding on it would hold forever. In a partial clone
  git would fetch that head to answer, so `GIT_NO_LAZY_FETCH=1` stops it. A git too old to know
  the variable still fetches.
- **A shallow clone is why the test is not `--is-ancestor`.** After `git fetch --depth 1` a newer
  head has no parents here, and `--is-ancestor` gives it the same exit `1` as an older head.
- **A fork's branch is never held.** Only the name would match: a fork's `main` is not the local
  `main`. `isCrossRepository` tells them apart. A run that pushes to its own fork gets no hold.
- **A diverged branch is held**, because that is what an amend or a rebase looks like before its
  push lands. A branch that somebody rewrote on the forge looks the same once it is fetched, and
  stays held until the local branch is updated. The line names both commits for that reader.
- **The local branch, not `origin/<branch>`.** Git moves `origin/<branch>` only after the push
  lands, so a poll that runs before the push would find the two equal and report green.
- **It is read again on every poll**, so one watch stays right across later pushes. A commit
  given once, when the watch starts, would be wrong after the next push.
- **Nothing is held when the comparison cannot be made**: no checkout, no such branch in it, or
  no `git`. The watcher then trusts the forge and says nothing about it.
- **The end of a hold starts a new generation**, so the current state is said again. The forge can
  answer with an earlier head after the watch has already reported the new one. Without this, every
  line about the new head is already in the map, and the stream ends on `CHECKS held`.

**`github-api.sh pr-checks` makes the same comparison**, because a run also reads the check list by
hand. It reads the working directory, and compares only when that checkout's `origin` is the
repository it was asked about: in a checkout of a fork, a branch with the same name is another
branch. When the forge's head lacks the newest local commit, it prints one `error` object that
names both commits, lists no check and exits `1`. In every case that this section reports as
usual, it lists the checks as before.

## Green needs a second poll

The forge lists only the checks that are registered. A job with `needs:` registers after the last
job it waits for has ended, 0 to 1 second later in the two builds that were measured. A poll in
that second finds every check green and one check missing. So the watcher could say `complete and
green`, and tick `pipeline`, before the last check existed (OLY-716).

Green is therefore said only when two polls in a row find every check green, with the same head,
the same generation and the same check names. The first of them says `WAITING all n registered
check(s) are green …`, which the suggested filter does not carry.

| Between two green polls | The count of green polls |
| -- | -- |
| a new head, or the end of a hold | starts again |
| a check that runs or failed, no check at all, or a hold | starts again |
| another set of check names, with the same count or not | starts again |
| a poll that failed | stays, because it saw nothing |

- **An unchanged check list is not enough.** With one check running, one poll lists two checks.
  The running one ends, a third registers a second later, and a poll between the two lists the
  same two. Both polls have to be green.
- **The names are compared, not the count.** One check can go as another comes. The order does
  not matter.
- **A failure is reported on the first poll that sees it.** A check that registers later cannot
  make it untrue.
- **The first green poll sends `reconcile` no check counts.** A finished count would tick
  `pipeline` too early. An unfinished one would reopen a finished `pipeline` at each re-arm of
  the 30-minute `Monitor`, and each such write clears the stale-page count. Without a count,
  `reconcile` leaves `pipeline` as it is and writes the other facts: the threads, the verdict,
  the description, a conflict.
- **A check that the run leaves out of green keeps the watcher from ever saying it.** That is the
  failed job of a reviewer that declined a change as too large, or an apply status that stays
  pending until the apply. `autopilot` Step 6 reads two check listings instead.
- **It costs one `SLEEP`**, 60 seconds, on each green result.
- **The limit is one poll.** A check that registers later than that, after all the others are
  green, still gets an early green. Nothing in the forge's answer says that it will come.

## `--repo` exists because the watcher may not run in the checkout it watches

`reconcile` derives `commit` and `implement` from the branch's own commits, and
`run-checklist.py` resolves the repository as `--repo`, else the `--stage`'s recorded `path`,
else `os.getcwd()`. This script passes no `--repo` of its own, so without the flag, and
without a stage that records its path, those two items are read out of **whatever
directory the watcher happens to be standing in**.

That is fine while the watcher runs inside the checkout, and it is wrong the moment it does
not — which `autopilot` Step 5 now requires, because a watcher inside the worktree Step 10d
reclaims fails on the harness's trailing `pwd`. The recipe therefore `cd`s outside every
repository, and that `cd` is exactly what breaks the derivation. Measured three ways:

| `reconcile` run from | Result |
| -- | -- |
| the checkout | `(commit=done, implement=done)` |
| `/tmp`, no `--repo` | `unchanged:` |
| `/tmp`, `--repo <checkout>` | `(commit=done, implement=done)` |

**The middle row is the one to understand: it exits `0` and prints `unchanged:`.** Nothing
reports it, the page simply shows two items pending for the whole run, and the state it was
asserting — *no commits on this branch* — is indistinguishable from the state where the
question could not be asked at all. Absence is not evidence, and this is the shape of that
failure arriving as a side effect of a fix for a different one.

So pass `--repo <the checkout>` whenever `--checklist` is passed and the watcher is not
running inside that checkout. Pass it without a checklist too when the pull request's branch is
in a local checkout, because the comparison above reads the same path.
`tests/check-watcher-cwd-rule.py` requires the flag only beside `--checklist`: a watch on a
branch that no checkout here holds has no path to give.

## A conflict is reported, because otherwise it is an absence

On GitHub a conflicted pull request gets **no checks at all**. A `pull_request` workflow runs
against the merge commit at `refs/pull/<n>/merge`, and that commit cannot be created while
the branch conflicts — so the conflict presents as an absence of output rather than as a
failure, and the watch emitted

```
CHECKS none reported yet
```

for as long as it lasted. That is the same line a healthy pull request emits in the first
few seconds after a push, so a permanent condition was reported in the words used for a
transient one. OLY-280 is what that cost: a full 30-minute window emitting that line,
expiring, being re-armed, and emitting it again. It was found by reading `pr-status` by
hand, which is the step this tool exists to remove.

So the query asks for `mergeable` and `mergeStateStatus`, and a conflict gets a line of its
own naming **the consequence** rather than the state. `MERGEABLE=CONFLICTING` tells a run
nothing it can act on; that no checks will ever arrive until the conflict is resolved is the
part that changes what the run does next. A `BEHIND` branch gets its own line for the same
reason — the forge will refuse the merge, which is a different consequence from a conflict
and is invisible in every other line this tool emits.

**It is reported and never terminal.** A conflict is resolvable and the watch has to still
be running afterwards to see the checks that follow. A new terminal state here would
reintroduce the OLY-260 defect from the other direction, which is why
`tests/check-forge-watch.sh` asserts both halves: the line is emitted, and the watch reaches
its poll budget with it.

**It costs no extra request.** Both are fields on the pull request the one `gh api graphql`
call per poll already fetches — the same argument that put `--checklist` on that call.

### It reaches the run checklist as well as the stream, on the item the consequence lands on

A `MERGE` line wakes the run and reaches nobody else. The checklist is the artefact the user
opens on a phone mid-run, so `sync_checklist` forwards both values to `reconcile` as
`--mergeable` and `--merge-state`, on the call it was already making. An absent field sends
no flag at all.

**Which item carries it was measured rather than chosen.** The obvious target is `merge`, and
`merge` is **pending** for the whole window a conflict occurs in — `observed()` emits the merge
blocker with `only_when="in-flight"`, so a blocker aimed there alone reaches the page on no
ordinary run. Promoting `merge` instead is not available either: `standing()` reads any
in-flight item as healthy, so a `merge` promoted at pipeline time would mask a stalled run.

So the conflict takes **`pipeline`**, which is in flight and otherwise reads *the forge has
reported no checks yet* — the identical line a healthy new push gets — and takes **`merge`** as
well, ahead of *a green pipeline*, for the run already at its merge gate. `BEHIND` sits beneath
it on `merge` only, its consequence being a refused merge rather than an absent pipeline.

**The pipeline half sits ahead of the whole check-count ladder, not inside its zero-check arm.**
Gated on *no checks reported* it reaches the page only for the first few seconds of a request,
and the ordinary ordering is the other one: the checks go green, the base then advances, and the
forge flips `mergeable` on an unchanged head whose check runs are already recorded against it. So
the conflict would have a home early and none afterwards, which is the silent absence this whole
signal exists to remove. A conflicted head's green checks are stale by construction here anyway —
the pipeline runs against a merge commit that cannot be created while the branch conflicts — so
reporting `pipeline` as in-flight is honest rather than merely louder.

**`UNKNOWN` may not fall through to *nothing; the gates are clear*.** That is the one derived
blocker asserting a negative, and mergeability is computed asynchronously, so an `UNKNOWN`
arriving one poll after a conflict would overwrite the conflict blocker with it and report a
branch that cannot merge as clear to merge. It takes a rung of its own instead, naming what is
true: the forge has been asked and has not answered. An **absent** field is a different thing and
says nothing at all, which is what keeps every caller that passes no mergeability working.

**It is reported and never held.** Resolving a conflict is an ordinary push, so refusing the
`merge` tick over one would fire on a run doing exactly the right thing.

### Why the forge's field and not `git merge-tree`

`git merge-tree --write-tree` would classify the same conflict locally, for free, and would
name the conflicting file, which the forge's field does not. It is still the wrong signal
*here*, for two reasons.

**This tool must work with no repository.** It takes `<owner> <repo> <pr-number>`, and `--repo` is
optional. The comparison of heads above can fall back to the forge's answer when there is no
checkout. A conflict that only a local read could see would go unreported there, which is the
silence this line exists to remove.

**The local check already runs where it is actionable.** autopilot Step 9 takes exactly that
`merge-tree` reading under the merge claim, which is why the second sighting of this bug was
caught at the merge gate rather than by the watch window. A second copy here buys nothing
the first does not already cover, at the cost above.

### Why this one enumerates the bad value

The section below says terminal states are decided by the benign set and never the failing
one. This line does the opposite — it tests for `CONFLICTING` — and that is correct rather
than an exception to be tidied away later.

The rule exists because `CheckConclusionState` is an **open** set GitHub extends: it already
carried `STARTUP_FAILURE` when the first version of this tool shipped, so enumerating the
values it knew left a value it did not reading as "still running" forever. `MergeableState`
is closed and has three values — `MERGEABLE`, `CONFLICTING`, `UNKNOWN` — confirmed by
introspecting the schema rather than from memory.

And one of those three is **transient by design**. GitHub computes mergeability
asynchronously, so `UNKNOWN` is the ordinary first answer after every push, and a merged
pull request reads `UNKNOWN` too (measured). Treating the non-benign values as a conflict
would therefore emit a false conflict line on almost every run — a report that fires on
correct behaviour, which is the one thing worse here than a report that is missing.
`UNKNOWN` and an empty field both say nothing, which leaves the watcher exactly as it was
rather than making it wrong.

`mergeStateStatus` is advisory for the same reason: it is only ever read to distinguish
`BEHIND`, and the conflict line does not depend on it. Note that it needs **no**
`merge-info-preview` accept header any more — it resolves on the plain query, measured, so
the caution against depending on a preview field no longer applies to it.

## A carried-forward verdict is aged, because it is reported in a fresh one's words

GitHub keeps `reviewDecision` at `CHANGES_REQUESTED` until a reviewer submits another
review, so a push that re-triggers the reviewer leaves the verdict standing and the watch
re-emitted it on the new head in exactly the words a reviewer blocking *this* head gets.

`autopilot` Step 6 routes those two states to **opposite** branches — branch 1 works a
finding through `fix-feedback` and pushes, branch 5 keeps waiting — and the line could not
separate them. OLY-318 is what that cost: on Demeter#86 the run read the re-emitted line as
branch 1 and went looking for a finding, and there was none to find. The blocking review's
body was empty and its one inline thread was already resolved, so settling it took a
separate `pr-review-list` call by hand — which is the step this tool exists to remove.

So the query asks for the newest opinionated reviews and the head commit's own date, and a
verdict that predates the head gets a line naming **the consequence**: no verdict has been
submitted against this head. That mirrors the `MERGE conflicting` line — two SHAs differing
tells a run nothing it can act on.

**The line states that fact and prescribes no wait, which is a correction rather than a
hedge.** A first draft ended *wait for the re-review rather than hunting for a finding to
work*, and that instruction is wrong whenever the head moved for a reason other than fixing
the finding — merging the base in to clear a `MERGE behind` line, which the consuming step's
own branch list prescribes, or a docs commit, or the pre-merge base merge. The finding is then
live and unaddressed and the run has been told to wait for it. Worse, the line is emitted
**above** the `THREADS unresolved=` line that the consuming step gives strict priority to, so
one poll delivered two contradictory instructions. The classification was never the problem;
reading *the verdict is not about this head* as *there is nothing to work* was. So the line
points at the finding instead, which is the right move either way: the verdict cannot tell you
whether the finding stands, and the finding itself can.

**It rides the `REVIEW ` prefix**, which the suggested filter already carries, so there is no
filter change and no silent regression of the `CHECKS `/`MERGE ` kind.

**The query extracts the two stamps and the shell does the comparison**, which is a testing
decision rather than a stylistic one. `tests/check-forge-watch.sh` replaces `gh` with a stub
that prints the unit-separated line, so nothing in the `--jq` program is ever executed by the
suite — a first draft classified `stale`/`fresh` inside jq and the test asserted the word it
had itself written down. Inverting the comparison passed. With the decision in
`verdict_predates_head()` the fixtures carry two measured timestamps and the test drives the
real arithmetic, and inverting it fails.

Both stamps are reduced to their digits and compared as integers rather than as text, so no
locale's collation is involved. Two stamps of **differing precision** are refused instead,
because a head stamped to milliseconds against a review stamped to seconds compares the
review's shorter number as the smaller one — a false *stale*, which is the one direction this
line must not be wrong in. Equal stamps are not stale either: a review submitted in the head
commit's own second cannot be told apart from one of it.

**It is reported and never terminal.** A stale verdict resolves itself the moment the
reviewer re-runs, so the watch has to survive it — a new terminal state here would
reintroduce the OLY-260 defect from the other direction.

**The stale line and the plain one are different text**, so a transition between them on one
head is emitted rather than swallowed by `say_once`. It goes **both** ways, and a first draft
of this section claimed otherwise — that `submittedAt` only grows while a head's
`committedDate` does not, so a fresh verdict stays fresh. The stamp is `max` over the
*current* blocking set, and that set can **shrink**: two reviewers on a head committed 10:00,
B blocking at 09:50 and A at 10:05, read fresh on A's stamp; A then approves, leaving the
blocking set, and `max` drops to B's 09:50, so the same head now reads stale. The behaviour is
right — B's verdict does predate the head — and only the stated reason was wrong, which on
this repository is the worse of the two things to get wrong.

### Why timestamps and not the review's own commit

The obvious fix is `latestReviews{commit{oid}}` compared against the head, and it does not
work. OLY-343 established that a review's commit id **follows the pull request head** while
that review is the newest, freezing only once a later review supersedes it.

Demeter#86 shows both halves. Its blocking review reads `commit_id 9bbea36` today, which
looks like exactly the evidence wanted — but only *because* a later approval froze it. When
the watch re-emitted the line that review was the newest, so its commit id was tracking the
head and the comparison would have answered **fresh**. The same pull request's approval,
submitted `01:04:27`, now names `023f80d`, a commit created `01:09:31` — five minutes after
the review existed.

`review_id` and `submitted_at` are the fields that do not move. A commit must exist before it
can be reviewed, so `submittedAt < committedDate` **proves** the review predates the head's
existence and cannot be a judgement of it. On the OLY-318 incident the blocking review was
submitted `00:59:55` against a head committed `01:03:03`: stale, correctly, where the commit
comparison would have said otherwise.

### `committedDate` is commit time, not push time, and that error is one-directional

There is no push time to anchor on: `Commit.pushedDate` still resolves and returns **null**
(measured), so the commit's own date is what there is.

That under-reports. A merge of the base made locally at 10:00 and pushed at 10:20 carries
`committedDate 10:00`, so a review submitted at 10:10 against the previous head reads as
*fresh* and gets the plain line — which is the behaviour this tool had all along, so the
failure is to the status quo rather than to something wrong.

**Over-reporting needs a committer clock set ahead, and that is bounded rather than merely
noted.** The stamp is whatever the pusher's clock or `GIT_COMMITTER_DATE` said and GitHub does
not rewrite it, so a clock ten minutes fast makes a head pushed at 12:00 carry 12:10, and a
genuine blocking review submitted at 12:05 reads as predating it — the one direction this line
must not be wrong in, arriving without anybody having to be malicious. So a head whose own
stamp is in the **future** is never grounds for the claim: `verdict_predates_head` compares it
against the current UTC second first and declines. That fails the safe way twice over, since a
local clock running *behind* only sends the comparison back to the plain line.

### Why `latestOpinionatedReviews`

`reviewDecision` is computed from the latest **opinionated** review per reviewer — `APPROVED`
or `CHANGES_REQUESTED` — so that is the connection the aged value has to be drawn from. Read
from `latestReviews` instead, a reviewer's later `COMMENTED` review would supply the
timestamp while the blocking verdict it does not clear supplies the decision, and a stale
verdict would read as fresh.

**That masking is not demonstrable on this repository**, and the choice rests on the
definition rather than on an observed failure: the only reviewer here is the bot, and
Demeter#110 shows GitHub excluding the author's own fourteen `COMMENTED` reviews from both
connections. Both resolve on the plain query with no accept header, measured — the caution
that applied to `mergeStateStatus` does not apply to either.

**An empty answer is not a fresh one.** No `CHANGES_REQUESTED` node, or no `committedDate`,
means the question could not be asked, and the plain line is left exactly as it was. That is
the same empty-value rule `UNKNOWN` mergeability follows one section up.

**How the query and the jq program are covered, since the mechanism leans on two new
selections.** The stub replaces `gh`, so a fixture can say nothing about where the line it
prints came from — and a first draft of this section claimed that was simply a limit to be
documented, which it was not. Three things cover it. The comparison lives in the shell, so the
fixtures drive the real arithmetic. The `QUERY` line and the `JQ` program are read from the
script's own source and pinned — both selections present, both stamps emitted ahead of the body
in the order `read` consumes — which is what catches a selection or a jq entry being **deleted**,
the mutation that otherwise restores the pre-fix behaviour in silence while the suite stays
green. And where `jq` is installed the `JQ` program is extracted and **driven** against a
planted response, pinning the whole thirteen-field layout and that `max` takes the newest blocking
review rather than an older one or an approval's stamp.

That last check is skipped where `jq` is absent, which is the one place the checker reports
reduced coverage instead of failing: `jq` is not on every box that runs this suite, and the
whole reason this tool shells out to `gh api graphql --jq` is that it cannot depend on the
binary. Failing there would fire on a correct machine. What stays uncovered on such a box is the
field order and `max`, neither reachable without executing the program.

What nothing mechanical covers is whether `latestOpinionatedReviews` is the right connection to
read at all. That is a question about GitHub rather than about this code, and the smoke test at
the top of this file, run against a live request, is what settled it.

## An answered thread is not open work

`fix-feedback --autonomous` replies to a finding it rejects and leaves the thread unresolved,
because the reviewer decides whether the rejection holds. The watcher counted every unresolved
thread, and OLY-495 is what that cost: the run on TokenUsage#1 ticked `threads=done` with four
findings rejected, and the watcher put the item back in flight. It stayed there after the merge.

So a thread is **answered** when it has more than one comment and the watcher's own account
wrote the last one (`viewerDidAuthor`). Both the `THREADS` line and the count that `reconcile`
gets leave answered threads out. `run-checklist.py` needs no rule of its own: a count of 0 with
no verdict leaves the item as the run ticked it, and a count above 0 reopens it.

- **The comment count is not optional.** The run posts its own findings from the same account,
  so a thread with one comment by that account is a finding nobody worked yet.
- **A reviewer's reply reopens the thread**, because the last comment is no longer the run's.
- **A missing field reads as open.** The `PR` line carries the raw count, and the shell takes
  answered threads off it.
- **The decision is in the shell** (`answered_by_run()`), for the reason the verdict comparison
  above is: the suite's `gh` stub never runs the `--jq` program.

**`THREADS` is said on every change of the count, not once per commit.** A rejection pushes no
commit, so the reviewer's reply lands on the head that already had `unresolved=1` reported, and
`say_once` would swallow it. The page would reopen the item with nothing to wake the run.

**The limit is the shared account.** The run posts as the user, so a reply the user writes on a
rejected thread reads as the run's own answer and does not reopen it. A new thread the user opens
has one comment and still counts, until the user adds a second comment to it. Where the watcher and the replies use different accounts, no
thread reads as answered, and the count is the raw one.

## Why it uses only `gh`

One `gh api graphql` call per poll, with `--jq`, is all it asks of the forge. Its two `git` reads
are local, and it works without them.

- **No external `jq`.** It is not installed on `piserver`, where phone sessions run the
  same skills a laptop runs. A loop built from the external binary fails on every poll
  there, and a `2>/dev/null` around it makes that look like an empty result.
- **No `gh <subcommand> --json`.** The Pi's `gh` is an older build and `--json` support
  differs per subcommand; `gh pr checks --json` is the one already observed missing.
  `gh api graphql` is stable across both.
- **Not `github-api.sh`.** That script exits when `~/.secrets` has no
  `GITHUB_PERSONAL_ACCESS_TOKEN` line. The Pi has none: its token lives in `gh`'s own
  credential store, so `gh` works there and the script does not. Where the line exists, the
  watcher hands it to `gh` as `GH_TOKEN` through `forge-token.py`, so both read one token.
- **No bash 4.** macOS ships `/bin/bash` 3.2, so the script uses no associative array,
  `mapfile` or `readarray`. `tests/check-forge-watch.sh` refuses all three and runs one
  fixture under `/bin/bash`.

## Terminal states are decided by the benign set, never the failing one

A check is **still running** only while its `status` is not `COMPLETED`, and a conclusion
counts as **green** only when it is `SUCCESS`, `NEUTRAL` or `SKIPPED`. Everything else is
terminal and failed, including a value this script has never heard of.

That is the opposite of the obvious design, and the reason is that the obvious design is
the bug this tool exists to prevent. The first version listed the conclusions it knew, and
GitHub's `CheckConclusionState` already carried one it did not — `STARTUP_FAILURE` — so a
check failing that way would have been counted as pending on every poll and the watch
would have run forever. Enumerating an open set leaves that hole open; enumerating the
closed set cannot. Both directions now fail safe: a watch that stops early and says why is
recoverable, and one that silently reads an unknown value as green is worse than one that
never started.

`tests/check-forge-watch.sh` pins this, including a deliberately invented
`SOME_FUTURE_STATE`.

## Two failure modes it is built around

**A failed poll emits, and a repeated one is terminal.** `|| true` around a poll is right
for one dropped request and wrong for a missing binary, which fails identically on every
attempt — that is how a watch stays alive, reports nothing it was armed for, and never
exits. So each failure prints `POLL ERROR` with the real stderr, and `MAX_ERRORS` of them
in a row ends the watch loudly.

**An empty answer is not a healthy one.** A response carrying no pull-request state is
reported as a failed poll naming the repo and number, not as "nothing to report" — a wrong
number would otherwise read as a PR that simply has no checks yet, forever.

## Where it runs from

Give it a working directory the run cannot delete. A watcher started inside a worktree
that autopilot Step 10d later reclaims fails on the harness's trailing `pwd`, so a script
that exited `0` is reported as exiting `1`.
