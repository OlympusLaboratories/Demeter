#!/usr/bin/env bash
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WATCH="$REPO/tools/forge-watch/watch.sh"

if [[ "${1:-}" == rules ]]; then
  cat <<'EOF'
forge-watch's terminal-state classification

  a check is still running only while its status is not COMPLETED
      so a conclusion GitHub adds later cannot read as "still running"
  a conclusion outside SUCCESS, NEUTRAL and SKIPPED is a failure
      so a conclusion GitHub adds later cannot read as green either
  STARTUP_FAILURE is settled and is a failure
  a status of EXPECTED is still running, not complete
  a merged pull request is terminal immediately
  a closed one is terminal and syncs the checklist on its way out

  --queue, driven with a stub queue.py:
    a value-less, empty or non-url --queue is refused before the watch starts
    a poll publishes the page, passing owner/repo as the slug and the url as
      --page, so no poll spends a call resolving the page it was given
    a terminal poll publishes too, which is how the merge reaches the page
    an unchanged page emits nothing, since the publisher reports it
    exit 3 is said once, drops --queue, and never kills the watch
    any other failure is a QUEUE ERROR line, said once, and never fatal
    no --queue writes no page at all
    QUEUE is absent from the suggested filter in the README: the page carries
      its own poll, so waking the session on a queue movement in someone
      else's run would spend a turn for nothing. the line is asserted to be
      THERE before QUEUE is refuted in it, a reworded filter the grep no longer
      finds leaving an empty string that any refutation passes over
  checks settling is reported, never terminal, while the request is still open
  green needs two polls in a row that find every check green, on the same head and
      with the same check names, in any order. the count is not enough, because one
      check can go as another comes. a check that has not registered is not in the
      answer, so one poll proves nothing about it. driven with a check that starts
      after the first green poll, one that starts when the last running one ends, one
      that registers already green, a different set with the same count, a re-run
      between two green polls and a new head
  the first green poll says WAITING once and sends reconcile every fact but the
      check counts, so the page is current and pipeline is never told that it
      finished. the whole call is compared. a failed poll between the two green ones
      does not start the wait again
  a failure is reported on the first poll that finds every check finished
  a check result counts only while the forge's head contains the local branch's
      newest commit. an earlier head reports no green, no failure, no conflict and
      no check, says CHECKS held naming both commits, and sends reconcile
      --checks-total 0, which is what keeps pipeline in flight
  the forge catching up reports the new head as usual, and the end of ANY hold says
      the current state again: green, no checks yet and a conflict are each driven
      with a late answer that names an earlier head, and a swallowed one leaves the
      run on "held"
  an amended branch is held too: neither head contains the other, and that is how
      a rebase looks before its push lands
  a head that is ahead of the local branch, one this checkout has never seen, and a
      branch that is not in this checkout are all reported as usual, or a commit
      from a bot or a colleague would hold the watch forever
  a partial clone does not fetch the unknown head to compare it, and a newer head
      that `git fetch --depth 1` cut from its parents is reported, while a shallow
      clone still holds a head that lacks a local commit
  a fork's branch is never held, only its name matching the local one
  with no --repo the hold reads the working directory
  a merge ends the watch whether or not the head was held
  the same conclusion on a new head is reported again
  so is a re-run that settles the same way on an unchanged head
  a conflicting branch is reported, naming that no checks will arrive
  a conflict is NOT terminal: the watch runs on to its poll budget
  a conflict is said once per head and again on a new one
  a branch behind its base is reported, and says so rather than "conflicting"
  MERGEABLE, UNKNOWN and an absent field all report nothing
  a blocking verdict predating the current head is reported stale, naming the
      consequence -- no verdict has been submitted against this head -- rather
      than two SHAs, and pointing at the finding rather than prescribing a wait:
      the head moves for reasons that are not a fix for the finding, so "wait
      for the re-review" is an instruction that can be flatly wrong, and it
      contradicts the unresolved-threads line emitted under it
  one submitted after the head is reported plainly and never called stale
  a head stamped in the FUTURE is never grounds to call a verdict stale, that
      stamp being the committer's clock and so the author's to set
  the QUERY line and the JQ program are read from the script's own source: both
      selections present, both stamps emitted ahead of the body in the order
      `read` consumes, the last comment's author selected and the thread line emitted
  and where jq is installed the JQ program is driven, pinning the whole
      thirteen-field layout, that `max` takes the NEWEST blocking review, and the line
      each unresolved thread gets
  the two stamps are MEASURED ones: the stale pair is OLY-318's own incident, a
      blocking review submitted 00:59:55 against a head committed 01:03:03, and
      the fresh pair a request still reading CHANGES_REQUESTED on its final head,
      whose blocking review postdates it. the watcher does the comparison, so
      these drive it rather than asserting the answer it reached
  either stamp absent claims no staleness, the question not having been askable
  nor do two stamps of differing PRECISION: the fixture is a head stamped to
      milliseconds against a review stamped to seconds and genuinely LATER, where
      comparing digits reads the review's shorter number as the smaller one and
      answers a false "stale" -- the one direction this line may not be wrong in
  nor are equal stamps, a review submitted in the head commit's own second being
      indistinguishable from one submitted against it
  an approval is never called stale: the claim is scoped to the verdict it is about
  a stale verdict is NOT terminal: the watch runs on to its poll budget
  it is said once per head, again on a new head, and the stale-to-fresh
      transition on one head is emitted rather than swallowed as already said
  the new fields displace neither the mergeability flags nor the base64 body,
      which is the half a line-layout change breaks silently
  both mergeability values reach the reconcile call, and an absent one sends no
      flag at all -- the line is of no use on the page the user refreshes if it
      only ever reaches the watch stream
  an unresolved thread counts as open work unless it has more than one comment and
      the watcher's own account wrote the last one, which is the shape of a finding
      the run answered and left for its reviewer. one comment by that account is a
      finding nobody worked, a reviewer's last word reopens the thread, and a
      response carrying no thread line leaves the raw count standing
  the open count is what reaches reconcile, not the raw one
  the open count is said each time it changes, so 1, 0, 1 on one head is said
      twice: answering pushes no commit, so the reviewer's reply lands on the same
      head. an unchanged count is said once
  the README's Monitor filter carries TERMINAL, CHECKS and MERGE, and every
      alternative in it is a prefix watch.sh still emits
  a failed poll emits POLL ERROR carrying stderr, and MAX_ERRORS in a row exits 1
  gh is handed GITHUB_PERSONAL_ACCESS_TOKEN as GH_TOKEN from forge-token.py,
      driven through a stub reader so the real ~/.secrets is never read
  a GH_TOKEN or GITHUB_TOKEN already set is kept
  a reader that fails hands gh nothing, and the watch polls on gh's own login
  watch.sh uses no associative array, mapfile or readarray, because macOS's
      /bin/bash is 3.2 and rejects them; where /bin/bash exists one fixture runs
      under it and must still say an unchanged line exactly once

How the query and the jq program are covered, since the stub bypasses both. The
`gh` stub prints the unit-separated line itself, so a fixture can say nothing about
where that line came from -- and the first draft of this file proved the point by
asserting a stale/fresh word it had written into its own fixture, which left
inverting the comparison passing. Three things cover it now. The comparison lives
in the shell, so the fixtures drive the real arithmetic. The QUERY line and the JQ
program are read from the script's own source and pinned: both selections present,
and the two stamps emitted ahead of the body in the order `read` consumes -- which
is what catches a selection or a jq entry being deleted, the mutation that
otherwise restores the pre-fix behaviour in silence. And where `jq` is installed
the JQ program is EXTRACTED AND DRIVEN against a planted response, asserting the
whole thirteen-field layout and that `max` takes the newest blocking review rather
than an older one or an approval's stamp.

That last one is skipped where `jq` is absent, which is deliberate and is the one
place this file reports reduced coverage rather than failing: `jq` is not installed
on every box that runs this suite, and the whole reason watch.sh shells out to `gh
api graphql --jq` is that it cannot depend on the binary. The static pins run
everywhere. What is left uncovered on such a box is the field ORDER and `max`;
neither can be reached without executing the program, and failing the suite there
would fire on a correct machine.

What nothing here covers is whether `latestOpinionatedReviews` is the right
connection to read -- that is a question about GitHub rather than about this code,
and the README's smoke test against a live request is what settled it.

Also measured and recorded rather than asserted: dropping the emptiness guard on
the review stamp alone is behaviour-preserving, because an empty stamp has zero
digits against the head's fourteen and the precision guard refuses it first.
Weakening both guards together is caught.

Why this test exists. OLY-35 was a watcher that could not recognise the state it
was in, so it watched a finished pull request forever. The first version of this
tool reproduced it: `terminal_conclusion` enumerated the states it knew, and
GitHub's CheckConclusionState already carried one it did not -- STARTUP_FAILURE --
which would have been counted as pending on every poll. Enumerating the open set
is the bug. Both predicates now enumerate the *benign* set, which is closed, and
treat everything else as terminal and failed: a watch that stops early and says so
is recoverable, and one that never stops is the defect being fixed.

Why green is not terminal. OLY-260 was the other half of the same mistake: the
watch exited the moment every check went green, while the pull request was still
open and unmerged. Green on an open request is the normal mid-run condition of a
request waiting on a review verdict or another push — and a review round is
*expected* to push again, so `green -> push -> green` is the designed happy path
and the watch was guaranteed to have exited before the second push. Nothing
re-armed it. Only the request's own end states end the watch now; the `Monitor`
tool makes every line an event, so reporting green costs nothing and exiting on
it cost the whole run.

That made the dedup map outlive a commit for the first time, which is the second
assertion here: `say_once` keys on the head, so the same conclusion on a new head
is reported again. Keyed on the text alone, a check that failed, was fixed and
failed again would have been silent -- a live watch reporting nothing, which is
the one failure this tool exists to prevent.

Why green needs a second poll. A job that waits for another one registers only when
that one ends, measured 0 and 1 second later, so the check list is complete and
green for a moment while a job is still to come. The count of the poll before is no
help: it is unchanged at exactly that moment. Only a second green poll shows that
nothing followed.

Why an earlier head is held. OLY-639: a run started the watcher in the same batch
as its push, the first poll was answered with the head before the push, and the
watch reported that head's finished checks as green and ticked `pipeline`. The
comparison is with the local branch and not with `origin/<branch>`, because git
moves the second one only after the push lands, which is too late for a poll that
runs before it.

Why a conflict is reported and not terminal. OLY-280: the query asked nothing
about mergeability, and on GitHub a conflicted pull request gets no checks at all
-- the `pull_request` workflow runs against `refs/pull/<n>/merge`, which cannot be
created while the branch conflicts. So the conflict presented as `CHECKS none
reported yet`, which is the line a healthy request emits for its first few
seconds, and a permanent condition was reported in the words used for a transient
one. Both halves are asserted here, because a conflict that ended the watch would
reintroduce OLY-260 from the other direction: a conflict is resolvable, and the
watch has to survive it to see the checks that follow.

Why a carried-forward verdict is aged. OLY-318: GitHub holds `reviewDecision` at
CHANGES_REQUESTED until a reviewer submits another review, so a push that
re-triggers the reviewer left the old verdict standing and the watch re-emitted it
on the new head in the words a reviewer blocking *this* head gets. autopilot Step 6
routes those to opposite branches -- work the finding, or keep waiting -- so the run
went hunting for a finding that did not exist, the blocking review's body being
empty and its one thread already resolved.

Why timestamps and not the review's own commit. The ticket prescribed comparing
`latestReviews{commit{oid}}` against the head, and OLY-343 falsified it: a review's
commit id follows the head while that review is the newest and freezes only once a
later review supersedes it. On Demeter#86 the blocking review reads the old head
today only *because* an approval froze it; when the line was re-emitted that review
was the newest, so the comparison would have answered "fresh". `submitted_at` does
not move, and a commit must exist before it can be reviewed -- so submittedAt
earlier than committedDate *proves* the review predates the head.

Why the absent case is silent. `committedDate` is commit time, not push time, there
being no push time to read (`Commit.pushedDate` resolves and returns null), so a
merge made locally and pushed later under-reports -- to the behaviour this tool had
all along. No CHANGES_REQUESTED review and no committedDate are both "could not
ask", and leave the plain line exactly as it was, which is the empty-value rule
`UNKNOWN` mergeability already follows.

Why UNKNOWN is silent. `MergeableState` is a closed three-value set and GitHub
computes it asynchronously, so `UNKNOWN` is the ordinary first answer after a push
and on a merged request. A watcher that read every non-benign value as a conflict
would report one on almost every run, which is worse here than reporting none --
so the test pins silence for `MERGEABLE`, for `UNKNOWN`, and for a response that
carries no field at all.

The stub replaces `gh` on PATH and prints the unit-separated lines the real
`gh api graphql --jq` would produce, so the classification is tested without a
network call or a token. With `STUB_OUT2` it answers differently from the second
poll on, which is how a push mid-watch is simulated. `STUB_EACH` gives each answer
to that many polls in a row.
EOF
  exit 0
fi

PASS=0
FAIL=0
STUB_DIR="$(mktemp -d)"
trap 'rm -rf "$STUB_DIR"' EXIT
unset GH_TOKEN GITHUB_TOKEN

cat >"$STUB_DIR/forge-token" <<'STUB'
#!/usr/bin/env bash
[[ -n "${STUB_TOKEN:-}" ]] || exit 1
printf '%s' "$STUB_TOKEN"
STUB
chmod +x "$STUB_DIR/forge-token"
export FORGE_TOKEN="$STUB_DIR/forge-token"

cat >"$STUB_DIR/gh" <<'STUB'
#!/usr/bin/env bash
if [[ -n "${STUB_TOKEN_LOG:-}" ]]; then
  printf '%s\n' "${GH_TOKEN:-}" >> "$STUB_TOKEN_LOG"
fi
if [[ -n "${STUB_FAIL:-}" ]]; then
  echo "gh: stubbed failure" >&2
  exit 1
fi
if [[ -n "${STUB_OUT2:-}" && -n "${STUB_COUNT:-}" ]]; then
  n=0
  [[ -f "$STUB_COUNT" ]] && n="$(cat "$STUB_COUNT")"
  n=$((n + 1))
  printf '%s' "$n" > "$STUB_COUNT"
  n=$(((n - 1) / ${STUB_EACH:-1} + 1))
  if [[ $n -ge 3 && -n "${STUB_OUT3:-}" ]]; then
    printf '%s\n' "$STUB_OUT3"
    exit 0
  fi
  if [[ $n -ge 2 ]]; then
    printf '%s\n' "$STUB_OUT2"
    exit 0
  fi
fi
printf '%s\n' "$STUB_OUT"
STUB
chmod +x "$STUB_DIR/gh"

cat >"$STUB_DIR/failing-checklist" <<'STUB'
#!/usr/bin/env bash
echo "stubbed checklist failure" >&2
exit 1
STUB
chmod +x "$STUB_DIR/failing-checklist"

run() {
  STUB_OUT="$1" MAX_POLLS="${2:-1}" SLEEP=0 \
    PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1
}

run_twice() {
  rm -f "$STUB_DIR/count"
  STUB_OUT="$1" STUB_OUT2="$2" STUB_COUNT="$STUB_DIR/count" MAX_POLLS=2 SLEEP=0 \
    PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1
}

run_thrice() {
  rm -f "$STUB_DIR/count"
  STUB_OUT="$1" STUB_OUT2="$2" STUB_OUT3="$3" STUB_COUNT="$STUB_DIR/count" \
    MAX_POLLS=3 SLEEP=0 \
    PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1
}

check() {
  local label="$1" output="$2" expected="$3"
  if grep -qF -- "$expected" <<<"$output"; then
    printf '  ok   — %s\n' "$label"
    PASS=$((PASS + 1))
  else
    printf '  fail — %s\n' "$label"
    printf '         wanted: %s\n' "$expected"
    printf '         got:    %s\n' "$(tr '\n' '|' <<<"$output")"
    FAIL=$((FAIL + 1))
  fi
}

refute() {
  local label="$1" output="$2" forbidden="$3"
  if grep -qF -- "$forbidden" <<<"$output"; then
    printf '  fail — %s\n' "$label"
    printf '         must not say: %s\n' "$forbidden"
    FAIL=$((FAIL + 1))
  else
    printf '  ok   — %s\n' "$label"
    PASS=$((PASS + 1))
  fi
}

PR_OPEN=$'PR\037OPEN\037false\037NONE\0370\037abc1234\037MERGEABLE\037CLEAN'
PR_PUSHED=$'PR\037OPEN\037false\037NONE\0370\037def5678\037MERGEABLE\037CLEAN'
PR_MERGED=$'PR\037MERGED\037true\037APPROVED\0370\037abc1234\037UNKNOWN\037UNKNOWN'
PR_CLOSED=$'PR\037CLOSED\037false\037NONE\0370\037abc1234\037UNKNOWN\037UNKNOWN'
PR_CONFLICT=$'PR\037OPEN\037false\037NONE\0370\037abc1234\037CONFLICTING\037DIRTY'
PR_CONFLICT_PUSHED=$'PR\037OPEN\037false\037NONE\0370\037def5678\037CONFLICTING\037DIRTY'
PR_BEHIND=$'PR\037OPEN\037false\037NONE\0370\037abc1234\037MERGEABLE\037BEHIND'
PR_UNKNOWN=$'PR\037OPEN\037false\037NONE\0370\037abc1234\037UNKNOWN\037UNKNOWN'
PR_NO_MERGE_FIELDS=$'PR\037OPEN\037false\037NONE\0370\037abc1234'

STALE_HEAD='2026-11-29T01:03:03Z'
STALE_REVIEW='2026-11-29T00:59:55Z'
FRESH_HEAD='2026-11-23T17:05:38Z'
FRESH_REVIEW='2026-11-23T17:11:04Z'

PR_BLOCK_STALE=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\037'"$STALE_HEAD"$'\037'"$STALE_REVIEW"
PR_BLOCK_STALE_PUSHED=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037def5678\037MERGEABLE\037BLOCKED\037'"$STALE_HEAD"$'\037'"$STALE_REVIEW"
PR_BLOCK_FRESH=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\037'"$FRESH_HEAD"$'\037'"$FRESH_REVIEW"
PR_BLOCK_NO_REVIEW=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\037'"$STALE_HEAD"$'\037'
PR_BLOCK_NO_HEAD=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\037\037'"$STALE_REVIEW"
PR_BLOCK_NO_AGE=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED'
PR_BLOCK_SAME_SECOND=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\037'"$STALE_HEAD"$'\037'"$STALE_HEAD"
PR_BLOCK_PRECISION=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\0372026-11-29T01:03:03.000Z\0372026-11-29T01:05:00Z'
PR_APPROVED_STALE=$'PR\037OPEN\037false\037APPROVED\0370\037abc1234\037MERGEABLE\037CLEAN\037'"$STALE_HEAD"$'\037'"$STALE_REVIEW"
PR_WITH_BODY=$'PR\037OPEN\037false\037NONE\0370\037abc1234\037MERGEABLE\037CLEAN\037\037\037bGVkZ2VyIGhlcmU='

PR_ONE_THREAD=$'PR\037OPEN\037false\037NONE\0371\037abc1234\037MERGEABLE\037CLEAN'
PR_TWO_THREADS=$'PR\037OPEN\037false\037NONE\0372\037abc1234\037MERGEABLE\037CLEAN'
UNWORKED_FINDING=$'\nTHREAD\0371\037true'
REVIEWER_OPENED=$'\nTHREAD\0371\037false'
RUN_ANSWERED=$'\nTHREAD\0372\037true'
REVIEWER_REPLIED=$'\nTHREAD\0373\037false'

PR_BLOCK_FUTURE_HEAD=$'PR\037OPEN\037false\037CHANGES_REQUESTED\0370\037abc1234\037MERGEABLE\037BLOCKED\0372099-01-01T00:00:00Z\037'"$STALE_REVIEW"

STALE_LINE="carried forward from before this head existed"

echo "forge-watch terminal-state classification"
echo

out="$(run "$PR_OPEN"$'\nCHECK\037build\037COMPLETED\037STARTUP_FAILURE')"
check "STARTUP_FAILURE is settled" "$out" "CHECK build STARTUP_FAILURE"
check "STARTUP_FAILURE is a failure" "$out" "CHECKS finished with failures"
refute "STARTUP_FAILURE is not pending" "$out" "still running"

out="$(run "$PR_OPEN"$'\nCHECK\037build\037COMPLETED\037SOME_FUTURE_STATE')"
check "an unknown conclusion is settled and failed" "$out" "CHECKS finished with failures"
refute "an unknown conclusion never reads as green" "$out" "complete and green"

out="$(run "$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037SUCCESS\nCHECK\037b\037COMPLETED\037NEUTRAL\nCHECK\037c\037COMPLETED\037SKIPPED' 2)"
check "SUCCESS, NEUTRAL and SKIPPED are green" "$out" "CHECKS all 3 check(s) complete and green"
refute "green on an open request is not terminal" "$out" "TERMINAL all"
check "green keeps the watch open to the poll budget" "$out" "poll budget reached after 2 poll(s)"

out="$(run "$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037SUCCESS' 3)"
check "green is still polled after it is reported" "$out" "poll budget reached after 3 poll(s)"
[[ "$(grep -c 'complete and green' <<<"$out")" == "1" ]] \
  && { printf '  ok   — a green that has not changed is said once\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — a green that has not changed is said once\n'; FAIL=$((FAIL + 1)); }

out="$(run "$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037FAILURE' 2)"
refute "a settled failure on an open request is not terminal either" "$out" "TERMINAL checks"
check "a settled failure keeps the watch open" "$out" "poll budget reached after 2 poll(s)"

out="$(run_twice "$PR_OPEN"$'\nCHECK\037build\037COMPLETED\037FAILURE' \
                 "$PR_PUSHED"$'\nCHECK\037build\037COMPLETED\037FAILURE')"
check "a new head is reported" "$out" "head=def5678"
[[ "$(grep -c 'CHECK build FAILURE' <<<"$out")" == "2" ]] \
  && { printf '  ok   — the same conclusion on a new head is reported again\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — the same conclusion on a new head is reported again\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run_thrice "$PR_OPEN"$'\nCHECK\037build\037COMPLETED\037FAILURE' \
                  "$PR_OPEN"$'\nCHECK\037build\037IN_PROGRESS\037' \
                  "$PR_OPEN"$'\nCHECK\037build\037COMPLETED\037FAILURE')"
check "a re-run on the same head is seen starting" "$out" "WAITING 1 of 1 check(s) still running"
[[ "$(grep -c 'CHECK build FAILURE' <<<"$out")" == "2" ]] \
  && { printf '  ok   — a re-run settling the same way on the same head is reported again\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — a re-run settling the same way on the same head is reported again\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }
[[ "$(grep -c 'CHECKS finished with failures' <<<"$out")" == "2" ]] \
  && { printf '  ok   — and so is the settle summary\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — and so is the settle summary\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run "$PR_OPEN"$'\nCHECK\037build\037IN_PROGRESS\037')"
check "an unfinished check keeps the watch open" "$out" "WAITING 1 of 1 check(s) still running"
refute "an unfinished check is not terminal" "$out" "TERMINAL all"

out="$(run "$PR_OPEN"$'\nCHECK\037legacy\037IN_PROGRESS\037EXPECTED')"
check "a status of EXPECTED is still running" "$out" "WAITING 1 of 1 check(s) still running"

out="$(run "$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037SUCCESS\nCHECK\037b\037COMPLETED\037FAILURE')"
check "one failure among greens still fails" "$out" "CHECKS finished with failures: b (FAILURE)"

out="$(run "$PR_MERGED"$'\nCHECK\037a\037COMPLETED\037SUCCESS')"
check "a merged pull request is terminal" "$out" "TERMINAL merged"

out="$(run "$PR_OPEN")"
check "no checks yet is reported, not assumed green" "$out" "CHECKS none reported yet"
refute "no checks yet is not green" "$out" "complete and green"

out="$(run "$PR_CONFLICT" 2)"
check "a conflicting branch is reported" "$out" "MERGE conflicting with the base"
check "and the line names the consequence" "$out" "no checks will arrive on this head"
refute "a conflict is not terminal" "$out" "TERMINAL conflict"
check "a conflict keeps the watch open" "$out" "poll budget reached after 2 poll(s)"
check "the conflict sits beside the empty check list it explains" "$out" "CHECKS none reported yet"

out="$(run "$PR_CONFLICT" 3)"
[[ "$(grep -c 'MERGE conflicting' <<<"$out")" == "1" ]] \
  && { printf '  ok   — a conflict is said once per head, not once per poll\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — a conflict is said once per head, not once per poll\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run_twice "$PR_CONFLICT" "$PR_CONFLICT_PUSHED")"
[[ "$(grep -c 'MERGE conflicting' <<<"$out")" == "2" ]] \
  && { printf '  ok   — a conflict on a new head is reported again\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — a conflict on a new head is reported again\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run "$PR_BEHIND" 2)"
check "a branch behind its base is reported" "$out" "MERGE behind the base"
check "and names its own consequence" "$out" "refuse the merge"
refute "behind is not reported as a conflict" "$out" "MERGE conflicting"
check "behind keeps the watch open too" "$out" "poll budget reached after 2 poll(s)"

out="$(run "$PR_OPEN")"
refute "a mergeable branch reports nothing" "$out" "MERGE "

out="$(run "$PR_UNKNOWN")"
refute "an UNKNOWN mergeability reports nothing" "$out" "MERGE "

out="$(run "$PR_NO_MERGE_FIELDS")"
refute "an absent mergeability field reports nothing" "$out" "MERGE "
check "and the rest of the poll still works" "$out" "STATUS state=OPEN"

out="$(run "$PR_MERGED")"
refute "a merged request reports no mergeability" "$out" "MERGE "
check "and is still terminal" "$out" "TERMINAL merged"

out="$(run "$PR_BLOCK_STALE" 2)"
check "a blocking verdict predating the head is reported stale" "$out" \
  "REVIEW decision=CHANGES_REQUESTED $STALE_LINE"
check "and the line names the consequence rather than two SHAs" "$out" \
  "no verdict has been submitted against it"
check "and points at the finding rather than prescribing a wait" "$out" \
  "read the finding itself rather than the verdict"
refute "it never prescribes an unconditional wait" "$out" "wait for the re-review"
refute "a stale verdict is not terminal" "$out" "TERMINAL stale"
check "a stale verdict keeps the watch open to its poll budget" "$out" \
  "poll budget reached after 2 poll(s)"
[[ "$(grep -c '^REVIEW ' <<<"$out")" == "1" ]] \
  && { printf '  ok   — a stale verdict is reported once, not beside the plain line\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — a stale verdict is reported once, not beside the plain line\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run "$PR_BLOCK_FRESH" 2)"
check "a verdict submitted after the head is reported plainly" "$out" \
  "REVIEW decision=CHANGES_REQUESTED"
refute "a fresh verdict is never called stale" "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_NO_REVIEW" 2)"
check "no blocking review behind the verdict still reports it" "$out" \
  "REVIEW decision=CHANGES_REQUESTED"
refute "and claims no staleness, the question not having been askable" "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_NO_HEAD" 2)"
check "a missing head date still reports the verdict" "$out" "REVIEW decision=CHANGES_REQUESTED"
refute "nor does a missing head date claim staleness" "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_FUTURE_HEAD" 2)"
check "a future-dated head still reports the verdict" "$out" "REVIEW decision=CHANGES_REQUESTED"
refute "a head stamped in the future is never grounds to call a verdict stale" \
  "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_NO_AGE" 2)"
check "both fields absent still reports the verdict" "$out" "REVIEW decision=CHANGES_REQUESTED"
refute "and claims no staleness either" "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_SAME_SECOND" 2)"
check "a verdict stamped in the head's own second still reports" "$out" \
  "REVIEW decision=CHANGES_REQUESTED"
refute "and is not called stale, the two being indistinguishable" "$out" "$STALE_LINE"

out="$(run "$PR_BLOCK_PRECISION" 2)"
check "a precision mismatch still reports the verdict" "$out" "REVIEW decision=CHANGES_REQUESTED"
refute "two stamps of differing precision are not compared as digits" "$out" "$STALE_LINE"

out="$(run "$PR_APPROVED_STALE" 2)"
check "an approval is reported plainly" "$out" "REVIEW decision=APPROVED"
refute "the staleness claim is scoped to the verdict it is about" "$out" "$STALE_LINE"

out="$(run_twice "$PR_BLOCK_STALE" "$PR_BLOCK_FRESH")"
[[ "$(grep -c '^REVIEW ' <<<"$out")" == "2" ]] \
  && { printf '  ok   — the stale-to-fresh transition on one head is not swallowed\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — the stale-to-fresh transition on one head is not swallowed\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run_twice "$PR_BLOCK_STALE" "$PR_BLOCK_STALE_PUSHED")"
check "a new head is reported" "$out" "head=def5678"
[[ "$(grep -c -- "$STALE_LINE" <<<"$out")" == "2" ]] \
  && { printf '  ok   — a verdict carried onto a new head is reported stale again\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — a verdict carried onto a new head is reported stale again\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run "$PR_BLOCK_STALE" 3)"
[[ "$(grep -c -- "$STALE_LINE" <<<"$out")" == "1" ]] \
  && { printf '  ok   — and said once per head, not once per poll\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — and said once per head, not once per poll\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(STUB_FAIL=1 MAX_POLLS=9 SLEEP=0 PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1)"
check "a failed poll emits with stderr" "$out" "POLL ERROR gh exit=1 gh: stubbed failure"
check "repeated failures give up" "$out" "consecutive failed polls"

out="$(run $'PR\037\037\037NONE\0370\037' )"
check "a response with no state is a failed poll" "$out" "POLL ERROR the response carried no pull-request state"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist 2>&1)"
check "a value-less --checklist is refused" "$out" "POLL ERROR --checklist needs a path"
refute "and does not fall through to the watch" "$out" "STATUS"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist= acme repo 7 2>&1)"
check "an empty --checklist= is refused" "$out" "POLL ERROR --checklist needs a path"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --stage 2>&1)"
check "a value-less --stage is refused" "$out" "POLL ERROR --stage needs an id"
refute "and does not fall through to the watch" "$out" "STATUS"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --stage= acme repo 7 2>&1)"
check "an empty --stage= is refused" "$out" "POLL ERROR --stage needs an id"

cat >"$STUB_DIR/echo-checklist" <<'ECHOCL'
#!/usr/bin/env bash
printf 'saw %s\n' "$*"
ECHOCL
chmod +x "$STUB_DIR/echo-checklist"

out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null --stage 2 acme repo 7 2>&1)"
check "--stage reaches the reconcile call" "$out" "--stage 2"

out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
refute "no --stage sends no stage at all" "$out" "--stage"

out="$(STUB_OUT="$PR_CLOSED" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "a closed request is terminal" "$out" "TERMINAL closed without merging"
check "and syncs the checklist on the way out" "$out" "--state CLOSED"

out="$(STUB_OUT="$PR_MERGED" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "a merged request syncs the checklist too" "$out" "--merged true"

out="$(STUB_OUT="$PR_CONFLICT" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "a conflict reaches the reconcile call" "$out" "--mergeable CONFLICTING"
check "and the merge state goes with it" "$out" "--merge-state DIRTY"

out="$(STUB_OUT="$PR_BEHIND" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "a behind branch reaches the reconcile call" "$out" "--merge-state BEHIND"
check "and its mergeability goes with it" "$out" "--mergeable MERGEABLE"

out="$(STUB_OUT="$PR_NO_MERGE_FIELDS" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
refute "an absent mergeability sends no flag" "$out" "--mergeable"
refute "nor an empty merge state" "$out" "--merge-state"
check "and the sync still happens without them" "$out" "--state OPEN"

out="$(STUB_OUT="$PR_BEHIND"$'\nCHECK\037build\037COMPLETED\037SUCCESS' MAX_POLLS=2 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the settled-and-green call site forwards them too" "$out" "--merge-state BEHIND"
check "and carries its mergeability" "$out" "--mergeable MERGEABLE"
check "which is the call site BEHIND actually arrives on" "$out" "--checks-total 1"

out="$(STUB_OUT="$PR_CONFLICT"$'\nCHECK\037build\037IN_PROGRESS\037' MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the pending call site forwards them" "$out" "--mergeable CONFLICTING"
check "and reports a check still running beside it" "$out" "--checks-pending 1"

out="$(STUB_OUT="$PR_MERGED"$'\nCHECK\037build\037COMPLETED\037SUCCESS' MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the merged call site forwards them" "$out" "--mergeable UNKNOWN"

out="$(STUB_OUT="$PR_CLOSED"$'\nCHECK\037build\037COMPLETED\037FAILURE' MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the closed call site forwards them" "$out" "--mergeable UNKNOWN"
check "and the failed call site is the one it took" "$out" "--checks-failed 1"

out="$(STUB_OUT="$PR_BLOCK_STALE" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the review age does not displace the mergeability flags" "$out" "--mergeable MERGEABLE"
check "nor the merge state beside them" "$out" "--merge-state BLOCKED"
check "nor the decision reconcile reads" "$out" "--review CHANGES_REQUESTED"

run_synced() {
  STUB_OUT="$1" MAX_POLLS=1 SLEEP=0 \
    RUN_CHECKLIST="$STUB_DIR/echo-checklist" \
    PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1
}

out="$(run_synced "$PR_ONE_THREAD$RUN_ANSWERED")"
refute "a thread the run answered is not open work" "$out" "THREADS"
check "and reconcile is told so" "$out" "--unresolved 0 --checks-pending"

out="$(run_synced "$PR_ONE_THREAD$UNWORKED_FINDING")"
check "a finding the run posted and nobody answered is open work" "$out" "THREADS unresolved=1"
check "and reconcile counts it" "$out" "--unresolved 1 --checks-pending"

out="$(run_synced "$PR_ONE_THREAD$REVIEWER_REPLIED")"
check "a reviewer's reply to an answered thread reopens it" "$out" "THREADS unresolved=1"
check "and reconcile hears of it" "$out" "--unresolved 1 --checks-pending"

out="$(run_synced "$PR_ONE_THREAD")"
check "a response with no thread line leaves the raw count standing" "$out" \
  "--unresolved 1 --checks-pending"

out="$(run_synced "$PR_TWO_THREADS$RUN_ANSWERED$REVIEWER_OPENED")"
check "only the answered thread is taken off the count" "$out" "THREADS unresolved=1"
check "and reconcile gets the same count" "$out" "--unresolved 1 --checks-pending"

out="$(run_thrice "$PR_ONE_THREAD$REVIEWER_OPENED" "$PR_ONE_THREAD$RUN_ANSWERED" \
                  "$PR_ONE_THREAD$REVIEWER_REPLIED")"
[[ "$(grep -c 'THREADS unresolved=1' <<<"$out")" == "2" ]] \
  && { printf '  ok   — a reply on the head that already had an open thread is said again\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — a reply on the head that already had an open thread is said again\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

out="$(run "$PR_ONE_THREAD$REVIEWER_OPENED" 3)"
[[ "$(grep -c 'THREADS unresolved=1' <<<"$out")" == "1" ]] \
  && { printf '  ok   — an unchanged thread count is said once\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — an unchanged thread count is said once\n'
       printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"; FAIL=$((FAIL + 1)); }

PLANTED="$STUB_DIR/planted"
plant() {
  git -C "$PLANTED" -c user.name=t -c user.email=t@example.invalid commit-tree "$TREE" "$@"
}
git init -q "$PLANTED"
TREE="$(git -C "$PLANTED" mktree </dev/null)"
OLD_HEAD="$(plant -m old)"
NEW_HEAD="$(plant -p "$OLD_HEAD" -m new)"
AHEAD_HEAD="$(plant -p "$NEW_HEAD" -m ahead)"
AMENDED_HEAD="$(plant -p "$OLD_HEAD" -m amended)"
git -C "$PLANTED" update-ref refs/heads/topic "$NEW_HEAD"

pr_at() {
  printf 'PR\037%s\037%s\037NONE\0370\037%s\037%s\037%s\037\037\037\037%s\037%s\nCHECK\037build\037COMPLETED\037%s' \
    "${5:-OPEN}" "${6:-false}" "$1" "${4:-MERGEABLE}" "${7:-CLEAN}" "$2" "${8:-false}" "${3:-SUCCESS}"
}

run_pushed() {
  rm -f "$STUB_DIR/count"
  STUB_OUT="$1" STUB_OUT2="${2:-$1}" STUB_OUT3="${3:-}" STUB_COUNT="$STUB_DIR/count" \
    MAX_POLLS="${POLLS:-1}" SLEEP=0 RUN_CHECKLIST="$STUB_DIR/args-checklist" \
    PATH="$STUB_DIR:$PATH" timeout 10 "${WATCH_SHELL:-bash}" "$WATCH" \
    --checklist /dev/null --repo "${CHECKOUT:-$PLANTED}" acme repo 7 2>&1
}

cat >"$STUB_DIR/args-checklist" <<'ARGSCL'
#!/usr/bin/env bash
args="$*"
printf 'saw %s\n' "${args#*--state}"
ARGSCL
chmod +x "$STUB_DIR/args-checklist"

HELD="CHECKS held: the forge answers for head ${OLD_HEAD:0:7} but the local branch is at ${NEW_HEAD:0:7}"

out="$(POLLS=2 run_pushed "$(pr_at "$OLD_HEAD" topic)")"
refute "a green that belongs to the head before the push is not reported" "$out" "complete and green"
refute "nor is any check of that head" "$out" "CHECK build"
check "the hold names both commits" "$out" "$HELD"
check "and reconcile hears of no checks, so pipeline stays in flight" "$out" \
  "--checks-pending 0 --checks-failed 0 --checks-total 0"
check "a hold keeps the watch open" "$out" "poll budget reached after 2 poll(s)"
if [[ "$(grep -c 'CHECKS held' <<<"$out")" == "1" ]]; then
  printf '  ok   — a hold that has not changed is said once\n'
  PASS=$((PASS + 1))
else
  printf '  fail — a hold that has not changed is said once\n'
  printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
  FAIL=$((FAIL + 1))
fi

out="$(run_pushed "$(pr_at "$OLD_HEAD" topic FAILURE CONFLICTING OPEN false DIRTY)")"
check "a failure of the head before the push is held" "$out" "$HELD"
refute "and is not reported as a failure" "$out" "CHECKS finished with failures"
refute "nor is that head's conflict" "$out" "MERGE "
refute "and reconcile is not told of the conflict" "$out" "--mergeable"
refute "nor of the merge state" "$out" "--merge-state"

out="$(POLLS=3 run_pushed "$(pr_at "$OLD_HEAD" topic)" "$(pr_at "$NEW_HEAD" topic)")"
check "the watch holds until the forge catches up" "$out" "$HELD"
check "and then reports the pushed head" "$out" "head=${NEW_HEAD:0:7}"
check "with its green" "$out" "CHECKS all 1 check(s) complete and green"
check "and its check count" "$out" "--checks-total 1"

out="$(STUB_EACH=2 POLLS=6 run_pushed "$(pr_at "$OLD_HEAD" "")" "$(pr_at "$OLD_HEAD" topic)" "$(pr_at "$OLD_HEAD" "")")"
if [[ "$(grep -c 'complete and green' <<<"$out")" == "2" ]]; then
  printf '  ok   — a hold that ends on the same head says its green again\n'
  PASS=$((PASS + 1))
else
  printf '  fail — a hold that ends on the same head says its green again\n'
  printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
  FAIL=$((FAIL + 1))
fi

out="$(run_pushed "$(pr_at "$AMENDED_HEAD" topic)")"
check "an amended branch is held until its push lands" "$out" "CHECKS held"
refute "and the head it replaces is not green" "$out" "complete and green"

for ahead in "$AHEAD_HEAD:a head ahead of the local branch" \
             "0123456789012345678901234567890123456789:a head this checkout has never seen"; do
  out="$(POLLS=2 run_pushed "$(pr_at "${ahead%%:*}" topic)")"
  check "${ahead#*:} is reported as usual" "$out" "complete and green"
  refute "${ahead#*:} is never held" "$out" "CHECKS held"
done

out="$(POLLS=2 run_pushed "$(pr_at "$OLD_HEAD" elsewhere)")"
check "a branch this checkout does not have is reported as usual" "$out" "complete and green"

out="$(run_pushed "$(pr_at "$OLD_HEAD" topic SUCCESS UNKNOWN MERGED true UNKNOWN)")"
check "a merge ends the watch on a head that would be held" "$out" "TERMINAL merged"
refute "and says nothing about a hold" "$out" "CHECKS held"

if [[ -x /bin/bash ]]; then
  out="$(WATCH_SHELL=/bin/bash run_pushed "$(pr_at "$OLD_HEAD" topic)")"
  check "the hold works under /bin/bash" "$out" "$HELD"
  out="$(WATCH_SHELL=/bin/bash POLLS=2 run_pushed "$(pr_at "$NEW_HEAD" topic)")"
  check "and so does the second green poll" "$out" "complete and green"
fi

A_GREEN="$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037SUCCESS'
A_RUNNING="$PR_OPEN"$'\nCHECK\037a\037IN_PROGRESS\037'
B_STARTED="$A_GREEN"$'\nCHECK\037b\037IN_PROGRESS\037'
AB_GREEN="$A_GREEN"$'\nCHECK\037b\037COMPLETED\037SUCCESS'
BA_GREEN="$PR_OPEN"$'\nCHECK\037b\037COMPLETED\037SUCCESS\nCHECK\037a\037COMPLETED\037SUCCESS'
C_GREEN="$PR_OPEN"$'\nCHECK\037c\037COMPLETED\037SUCCESS'
FINISHED="--checks-pending 0 --checks-failed 0"

out="$(run_pushed "$A_GREEN" | grep CHECKLIST)"
WANTED="CHECKLIST saw  OPEN --merged false --review NONE --unresolved 0 --mergeable MERGEABLE --merge-state CLEAN --publish"
if [[ "$out" == "$WANTED" ]]; then
  printf '  ok   — the first green poll sends reconcile every fact but the check counts\n'
  PASS=$((PASS + 1))
else
  printf '  fail — the first green poll sends reconcile every fact but the check counts\n'
  printf '         wanted: %s\n' "$WANTED"
  printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
  FAIL=$((FAIL + 1))
fi

out="$(POLLS=2 run_pushed "$A_GREEN" "$B_STARTED")"
refute "one green check is not green while a second one can still register" "$out" "complete and green"
refute "and reconcile is never told of a finished pipeline" "$out" "$FINISHED"
check "the first green poll says what it waits for" "$out" "WAITING all 1 registered check(s) are green"
check "and the late check is seen running" "$out" "WAITING 1 of 2 check(s) still running"
check "and reaches reconcile" "$out" "--checks-pending 1 --checks-failed 0 --checks-total 2"

out="$(POLLS=3 run_pushed "$A_RUNNING" "$A_GREEN" "$B_STARTED")"
refute "a job that registers when the last running one ends holds the green back" "$out" "complete and green"
refute "although the count did not change until then" "$out" "$FINISHED"

out="$(POLLS=2 run_pushed "$A_GREEN" "$AB_GREEN")"
refute "a check that registered already green starts the wait again" "$out" "complete and green"
out="$(POLLS=3 run_pushed "$A_GREEN" "$AB_GREEN" "$AB_GREEN")"
check "and the next poll reports both" "$out" "CHECKS all 2 check(s) complete and green"
refute "and never the first one alone" "$out" "CHECKS all 1 check(s)"

out="$(POLLS=2 run_pushed "$A_GREEN" "$C_GREEN")"
refute "another set of green checks with the same count starts the wait again" "$out" "complete and green"
out="$(POLLS=3 run_pushed "$A_GREEN" "$C_GREEN" "$C_GREEN")"
check "and is green when the next poll finds the same set" "$out" "CHECKS all 1 check(s) complete and green"
out="$(POLLS=2 run_pushed "$AB_GREEN" "$BA_GREEN")"
check "the same checks in another order are the same set" "$out" "CHECKS all 2 check(s) complete and green"

out="$(POLLS=3 run_pushed "$A_GREEN" "$A_RUNNING" "$A_GREEN")"
refute "two green polls with a running check between them are not two in a row" "$out" "complete and green"

out="$(run_twice "$A_GREEN" "$PR_PUSHED"$'\nCHECK\037a\037COMPLETED\037SUCCESS')"
refute "a green poll of the head before does not count for a new head" "$out" "complete and green"

out="$(run_thrice "$A_GREEN" $'PR\037\037\037NONE\0370\037' "$A_GREEN")"
check "a failed poll between two green ones does not start the wait again" "$out" "complete and green"

out="$(run "$A_GREEN" 3)"
if [[ "$(grep -c 'WAITING all' <<<"$out")" == "1" ]]; then
  printf '  ok   — the wait for the second green poll is said once\n'
  PASS=$((PASS + 1))
else
  printf '  fail — the wait for the second green poll is said once\n'
  printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
  FAIL=$((FAIL + 1))
fi

GREEN="$(pr_at "$NEW_HEAD" topic)"
CONFLICTED="$(pr_at "$NEW_HEAD" topic SUCCESS CONFLICTING)"
for state in "complete and green:$GREEN" "CHECKS none reported yet:${GREEN%%$'\n'*}" \
             "MERGE conflicting:${CONFLICTED%%$'\n'*}"; do
  out="$(STUB_EACH=2 POLLS=6 run_pushed "${state#*:}" "$(pr_at "$OLD_HEAD" topic)" "${state#*:}")"
  if [[ "$(grep -c "${state%%:*}" <<<"$out")" == "2" ]]; then
    printf '  ok   — a late answer with an earlier head does not swallow "%s"\n' "${state%%:*}"
    PASS=$((PASS + 1))
  else
    printf '  fail — a late answer with an earlier head does not swallow "%s"\n' "${state%%:*}"
    printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
    FAIL=$((FAIL + 1))
  fi
done

out="$(run_pushed "$(pr_at "$OLD_HEAD" topic FAILURE MERGEABLE OPEN false CLEAN true)")"
check "a fork's branch is reported although a local branch has its name" "$out" "CHECKS finished with failures"
refute "and is never held" "$out" "CHECKS held"

git -C "$PLANTED" config uploadpack.allowFilter true
git -C "$PLANTED" config uploadpack.allowAnySHA1InWant true
if git --no-lazy-fetch version >/dev/null 2>&1; then
  git clone -q --filter=blob:none --branch topic "file://$PLANTED" "$STUB_DIR/partial"
  out="$(CHECKOUT="$STUB_DIR/partial" POLLS=2 run_pushed "$(pr_at "$AMENDED_HEAD" topic)")"
  check "a head a partial clone has never seen is reported as usual" "$out" "complete and green"
  if GIT_NO_LAZY_FETCH=1 git -C "$STUB_DIR/partial" cat-file -e "$AMENDED_HEAD" 2>/dev/null; then
    printf '  fail — and the comparison does not fetch it\n'
    FAIL=$((FAIL + 1))
  else
    printf '  ok   — and the comparison does not fetch it\n'
    PASS=$((PASS + 1))
  fi
else
  printf '  --   this git cannot switch off lazy fetching, so the partial clone was not driven\n'
fi

git clone -q --depth 1 --branch topic "file://$PLANTED" "$STUB_DIR/shallow"
git -C "$STUB_DIR/shallow" fetch -q --depth 1 origin "$AHEAD_HEAD"
out="$(CHECKOUT="$STUB_DIR/shallow" POLLS=2 run_pushed "$(pr_at "$AHEAD_HEAD" topic)")"
check "a newer head that a shallow fetch cut from its parents is reported as usual" "$out" "complete and green"
UNPUSHED="$(git -C "$STUB_DIR/shallow" -c user.name=t -c user.email=t@example.invalid \
  commit-tree "$TREE" -p "$NEW_HEAD" -m unpushed)"
git -C "$STUB_DIR/shallow" update-ref refs/heads/topic "$UNPUSHED"
out="$(CHECKOUT="$STUB_DIR/shallow" run_pushed "$(pr_at "$NEW_HEAD" topic)")"
check "a shallow clone still holds the head before its push" "$out" "CHECKS held"

out="$(cd "$PLANTED" && STUB_OUT="$(pr_at "$OLD_HEAD" topic)" MAX_POLLS=1 SLEEP=0 \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" acme repo 7 2>&1)"
check "with no --repo the hold reads the working directory" "$out" "$HELD"

cat >"$STUB_DIR/body-checklist" <<'BODYCL'
#!/usr/bin/env bash
while [[ $# -gt 0 ]]; do
  if [[ "$1" == --body-file ]]; then
    printf 'body=%s\n' "$(cat "$2")"
    exit 0
  fi
  shift
done
echo "no --body-file was passed"
BODYCL
chmod +x "$STUB_DIR/body-checklist"

out="$(STUB_OUT="$PR_WITH_BODY" MAX_POLLS=1 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/body-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "the request body still decodes from behind the new field" "$out" "body=ledger here"

out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 CHECKLIST="" RUN_CHECKLIST=/nonexistent \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" acme repo 7 2>&1)"
refute "no --checklist means no sync is attempted" "$out" "CHECKLIST"

out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=2 SLEEP=0 \
  RUN_CHECKLIST="$STUB_DIR/failing-checklist" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --checklist /dev/null acme repo 7 2>&1)"
check "a failing sync is reported" "$out" "CHECKLIST ERROR"
check "a failing sync does not kill the watch" "$out" "poll budget reached after 2 poll(s)"
[[ "$(grep -c 'CHECKLIST ERROR' <<<"$out")" == "1" ]] \
  && { printf '  ok   — a repeated sync error is said once\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — a repeated sync error is said once\n'; FAIL=$((FAIL + 1)); }

cat >"$STUB_DIR/echo-queue" <<'ECHOQ'
#!/usr/bin/env bash
printf 'saw %s\n' "$*" >> "$QCALLS"
printf '%s\n' "${QOUT:-}"
exit "${QCODE:-0}"
ECHOQ
chmod +x "$STUB_DIR/echo-queue"
QCALLS="$STUB_DIR/queue-calls"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --queue 2>&1)"
check "a value-less --queue is refused" "$out" "POLL ERROR --queue needs a url"
refute "and does not fall through to the watch" "$out" "STATUS"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" --queue= acme repo 7 2>&1)"
check "an empty --queue= is refused" "$out" "POLL ERROR --queue needs a url"

out="$(MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue /some/local/path acme repo 7 2>&1)"
check "a --queue that is not a url is refused" "$out" "takes the page's http(s) url"
refute "and does not fall through to the watch" "$out" "STATUS"

: > "$QCALLS"
out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 QCALLS="$QCALLS" \
  QOUT="https://store.example/q/aaa" QUEUE_SCRIPT="$STUB_DIR/echo-queue" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue https://store.example/q/aaa acme repo 7 2>&1)"
check "--queue publishes the page" "$out" "QUEUE https://store.example/q/aaa"
check "and passes the repository as a slug" "$(cat "$QCALLS")" "publish acme/repo"
check "and passes the page url rather than resolving it" "$(cat "$QCALLS")" \
  "--page https://store.example/q/aaa"

: > "$QCALLS"
out="$(STUB_OUT="$PR_MERGED" MAX_POLLS=1 SLEEP=0 QCALLS="$QCALLS" \
  QOUT="https://store.example/q/aaa" QUEUE_SCRIPT="$STUB_DIR/echo-queue" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue https://store.example/q/aaa acme repo 7 2>&1)"
check "a terminal poll still writes the page" "$out" "QUEUE https://store.example/q/aaa"
check "so the merge itself reaches the page" "$out" "TERMINAL merged"

: > "$QCALLS"
out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 QCALLS="$QCALLS" \
  QOUT="unchanged: https://store.example/q/aaa" QUEUE_SCRIPT="$STUB_DIR/echo-queue" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue https://store.example/q/aaa acme repo 7 2>&1)"
refute "an unchanged page emits nothing" "$out" "QUEUE "
check "but the publish was still attempted" "$(cat "$QCALLS")" "publish acme/repo"

: > "$QCALLS"
out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=2 SLEEP=0 QCALLS="$QCALLS" QCODE=3 \
  QUEUE_SCRIPT="$STUB_DIR/echo-queue" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue https://store.example/q/aaa acme repo 7 2>&1)"
check "exit 3 is an ordinary answer" "$out" "QUEUE no artifact store"
check "and does not kill the watch" "$out" "poll budget reached after 2 poll(s)"
[[ "$(grep -c 'publish acme/repo' "$QCALLS")" == "1" ]] \
  && { printf '  ok   — and is not asked a second time\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — and is not asked a second time\n'
       printf '         got:    %s\n' "$(cat "$QCALLS")"; FAIL=$((FAIL + 1)); }

: > "$QCALLS"
out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=2 SLEEP=0 QCALLS="$QCALLS" QCODE=1 \
  QOUT="store unreachable" QUEUE_SCRIPT="$STUB_DIR/echo-queue" \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" \
  --queue https://store.example/q/aaa acme repo 7 2>&1)"
check "a failed publish is reported" "$out" "QUEUE ERROR store unreachable"
check "and does not kill the watch" "$out" "poll budget reached after 2 poll(s)"
[[ "$(grep -c 'QUEUE ERROR' <<<"$out")" == "1" ]] \
  && { printf '  ok   — a repeated publish error is said once\n'; PASS=$((PASS + 1)); } \
  || { printf '  fail — a repeated publish error is said once\n'; FAIL=$((FAIL + 1)); }

out="$(STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 QUEUE_SCRIPT=/nonexistent \
  PATH="$STUB_DIR:$PATH" timeout 10 "$WATCH" acme repo 7 2>&1)"
refute "no --queue means no page is written" "$out" "QUEUE"

FILTER_LINE="$(grep -F 'grep -E --line-buffered' "$REPO/tools/forge-watch/README.md" | head -1)"
check "the README still carries a suggested filter line" "$FILTER_LINE" "grep -E --line-buffered"
refute "QUEUE is deliberately outside the suggested filter" "$FILTER_LINE" "QUEUE"
refute "and so is WAITING, so the first green poll wakes nobody" "$FILTER_LINE" "WAITING"

QSRC="$(sed -n "/^QUERY='/p" "$WATCH")"
check "the query asks for the head commit's own date" "$QSRC" "committedDate"
check "and for the newest opinionated reviews" "$QSRC" "latestOpinionatedReviews"
check "with the stamp that does not move" "$QSRC" "submittedAt"
check "and for the branch the local tip is read from" "$QSRC" "headRefName"
check "and for whether that branch is in a fork" "$QSRC" "isCrossRepository"
check "and for who wrote each thread's last comment" "$QSRC" \
  "comments(last:1){totalCount nodes{viewerDidAuthor}}"

JSRC="$(sed -n "/^JQ='/,/'$/p" "$WATCH")"
JORDER="$(grep -oE 'committedDate|submittedAt|@base64' <<<"$JSRC" | tr '\n' ' ')"
[[ "$JORDER" == "committedDate submittedAt @base64 " ]] \
  && { printf '  ok   — the jq program emits the two stamps ahead of the body\n'
       PASS=$((PASS + 1)); } \
  || { printf '  fail — the jq program emits the two stamps ahead of the body\n'
       printf '         got:    %s\n' "$JORDER"; FAIL=$((FAIL + 1)); }

check "and it emits a line for each unresolved thread" "$JSRC" '["THREAD", (.comments.totalCount'

RORDER="$(grep -A1 'IFS=\$.\\037. read -r _ state' "$WATCH" | tr -s ' ' | tr '\n' ' ')"
check "and read consumes them in that same order" "$RORDER" "head_at blocked_at body64 branch fork"

if command -v jq >/dev/null 2>&1; then
  cat >"$STUB_DIR/response.json" <<'RESP'
{"data":{"repository":{"pullRequest":{
  "state":"OPEN","merged":false,"mergeable":"MERGEABLE","mergeStateStatus":"BLOCKED",
  "reviewDecision":"CHANGES_REQUESTED","body":"ledger here","headRefName":"topic","isCrossRepository":true,
  "latestOpinionatedReviews":{"nodes":[
    {"state":"CHANGES_REQUESTED","submittedAt":"2026-11-29T00:59:55Z"},
    {"state":"CHANGES_REQUESTED","submittedAt":"2026-11-29T01:20:00Z"},
    {"state":"APPROVED","submittedAt":"2026-11-29T09:00:00Z"}]},
  "reviewThreads":{"nodes":[
    {"isResolved":true,"comments":{"totalCount":4,"nodes":[{"viewerDidAuthor":false}]}},
    {"isResolved":false,"comments":{"totalCount":2,"nodes":[{"viewerDidAuthor":true}]}},
    {"isResolved":false}]},
  "commits":{"nodes":[{"commit":{
    "oid":"abc1234def","committedDate":"2026-11-29T01:03:03Z",
    "statusCheckRollup":null}}]}}}}}
RESP
  printf '%s' "${JSRC#JQ=\'}" | sed "s/'\$//" > "$STUB_DIR/prog.jq"
  JALL="$(jq -r -f "$STUB_DIR/prog.jq" "$STUB_DIR/response.json" | tr '\037' '|')"
  JOUT="$(head -1 <<<"$JALL")"
  check "the jq program lays the line out exactly as the fixtures do" "$JOUT" \
    "PR|OPEN|false|CHANGES_REQUESTED|2|abc1234def|MERGEABLE|BLOCKED|2026-11-29T01:03:03Z|2026-11-29T01:20:00Z|bGVkZ2VyIGhlcmU=|topic|true"
  refute "and never picks an older blocking review than the newest" "$JOUT" "00:59:55"
  refute "nor an approval's stamp" "$JOUT" "09:00:00"
  JTHREADS="$(grep '^THREAD|' <<<"$JALL" | tr '\n' ' ')"
  [[ "$JTHREADS" == "THREAD|2|true THREAD|0|false " ]] \
    && { printf '  ok   — and emits one line per unresolved thread, an unreadable one reading as open\n'
         PASS=$((PASS + 1)); } \
    || { printf '  fail — and emits one line per unresolved thread, an unreadable one reading as open\n'
         printf '         got:    %s\n' "$JTHREADS"; FAIL=$((FAIL + 1)); }
else
  printf '  --   jq is absent, so the extracted program was not driven; the static pins above stand alone\n'
fi

TOKEN_LOG="$STUB_DIR/token-log"
rm -f "$TOKEN_LOG"
out="$(STUB_TOKEN=from-secrets STUB_TOKEN_LOG="$TOKEN_LOG" STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 \
  PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1)"
check "gh is handed the token forge-token.py reads" "$(cat "$TOKEN_LOG" 2>/dev/null)" "from-secrets"

rm -f "$TOKEN_LOG"
out="$(GH_TOKEN=preset STUB_TOKEN=from-secrets STUB_TOKEN_LOG="$TOKEN_LOG" STUB_OUT="$PR_OPEN" \
  MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1)"
check "a GH_TOKEN already set is kept" "$(cat "$TOKEN_LOG" 2>/dev/null)" "preset"
refute "and is not replaced by the one forge-token.py reads" "$(cat "$TOKEN_LOG" 2>/dev/null)" "from-secrets"

rm -f "$TOKEN_LOG"
out="$(GITHUB_TOKEN=preset STUB_TOKEN=from-secrets STUB_TOKEN_LOG="$TOKEN_LOG" STUB_OUT="$PR_OPEN" \
  MAX_POLLS=1 SLEEP=0 PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1)"
refute "a GITHUB_TOKEN already set leaves GH_TOKEN alone" "$(cat "$TOKEN_LOG" 2>/dev/null)" "from-secrets"

rm -f "$TOKEN_LOG"
out="$(STUB_TOKEN_LOG="$TOKEN_LOG" STUB_OUT="$PR_OPEN" MAX_POLLS=1 SLEEP=0 \
  PATH="$STUB_DIR:$PATH" "$WATCH" acme repo 7 2>&1)"
check "a forge-token.py that fails still lets the watch poll on gh's own login" "$out" \
  "poll budget reached after 1 poll(s)"
if [[ -z "$(tr -d '\n' < "$TOKEN_LOG" 2>/dev/null)" ]]; then
  printf '  ok   — and gh is handed no token\n'
  PASS=$((PASS + 1))
else
  printf '  fail — a forge-token.py that fails still handed gh a token\n'
  FAIL=$((FAIL + 1))
fi

if grep -nE '(declare|local|typeset)[[:space:]]+-[[:alpha:]]*A|mapfile|readarray' "$WATCH" >/dev/null; then
  printf '  fail — watch.sh uses a bash 4 feature, which macOS'"'"'s /bin/bash 3.2 rejects\n'
  grep -nE '(declare|local|typeset)[[:space:]]+-[[:alpha:]]*A|mapfile|readarray' "$WATCH" | sed 's/^/         /'
  FAIL=$((FAIL + 1))
else
  printf '  ok   — watch.sh uses no associative array, mapfile or readarray\n'
  PASS=$((PASS + 1))
fi

if [[ -x /bin/bash ]]; then
  SYSTEM_BASH="$(/bin/bash -c 'printf %s "$BASH_VERSION"')"
  out="$(STUB_OUT="$PR_OPEN"$'\nCHECK\037a\037COMPLETED\037FAILURE' MAX_POLLS=2 SLEEP=0 \
    PATH="$STUB_DIR:$PATH" /bin/bash "$WATCH" acme repo 7 2>&1)"
  check "watch.sh runs under /bin/bash $SYSTEM_BASH" "$out" "poll budget reached after 2 poll(s)"
  if [[ "$(grep -c 'CHECK a FAILURE' <<<"$out")" == "1" ]]; then
    printf '  ok   — and says an unchanged line once there\n'
    PASS=$((PASS + 1))
  else
    printf '  fail — under /bin/bash %s an unchanged line was not said exactly once\n' "$SYSTEM_BASH"
    printf '         got:    %s\n' "$(tr '\n' '|' <<<"$out")"
    FAIL=$((FAIL + 1))
  fi
fi

README="$REPO/tools/forge-watch/README.md"
FILTER="$(grep -o 'grep -E --line-buffered "[^"]*"' "$README" | head -1 \
  | sed 's/.*--line-buffered "//; s/"$//')"
if [[ -z "$FILTER" ]]; then
  printf '  fail — the README still documents a Monitor filter\n'
  FAIL=$((FAIL + 1))
else
  printf '  ok   — the README documents a Monitor filter\n'
  PASS=$((PASS + 1))
  EMITS="$(grep -oE 'say(_once)? "[A-Z]+' "$WATCH" | sed 's/.*"//' | sort -u)"
  for want in TERMINAL CHECKS MERGE; do
    if grep -qE "(^|\|)${want}" <<<"$FILTER"; then
      printf '  ok   — the filter carries %s\n' "$want"
      PASS=$((PASS + 1))
    else
      printf '  fail — the filter does not carry %s, so the run is never woken by it\n' "$want"
      printf '         filter: %s\n' "$FILTER"
      FAIL=$((FAIL + 1))
    fi
  done
  for alt in $(tr '|' '\n' <<<"$FILTER" | grep -oE '^[A-Z]+'); do
    if grep -qx -- "$alt" <<<"$EMITS"; then
      printf '  ok   — the filter alternative %s is a prefix watch.sh emits\n' "$alt"
      PASS=$((PASS + 1))
    else
      printf '  fail — the filter matches %s, which watch.sh no longer emits\n' "$alt"
      printf '         emitted: %s\n' "$(tr '\n' ' ' <<<"$EMITS")"
      FAIL=$((FAIL + 1))
    fi
  done
fi

echo
if [[ $FAIL -gt 0 ]]; then
  echo "failed ($FAIL of $((PASS + FAIL)))"
  exit 1
fi
echo "passed ($PASS checks)"
