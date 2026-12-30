#!/usr/bin/env bash
set -uo pipefail

OWNER="${OWNER:-}"
REPO="${REPO:-}"
PR="${PR:-}"
SLEEP="${SLEEP:-60}"
CHECKLIST="${CHECKLIST:-}"
STAGE="${STAGE:-}"
CHECKLIST_REPO="${CHECKLIST_REPO:-}"
RUN_CHECKLIST="${RUN_CHECKLIST:-$HOME/.claude/scripts/run-checklist.py}"
QUEUE="${QUEUE:-}"
QUEUE_SCRIPT="${QUEUE_SCRIPT:-$HOME/.claude/tools/merge-queue/queue.py}"
FORGE_TOKEN="${FORGE_TOKEN:-$HOME/.claude/scripts/forge-token.py}"
MAX_POLLS="${MAX_POLLS:-0}"
MAX_ERRORS="${MAX_ERRORS:-3}"

usage() {
  cat >&2 <<'EOF'
Usage: watch.sh <owner> <repo> <pr-number>
   or: OWNER=<owner> REPO=<repo> PR=<number> watch.sh

  SLEEP        seconds between polls (default 60)
  MAX_POLLS    stop after this many polls; 0 means until a terminal state (default 0)
  MAX_ERRORS   consecutive failed polls before giving up (default 3)
  CHECKLIST    an items.json; every poll syncs its forge-observable items
               (open, pipeline, threads, merge) from what this poll saw, so the
               published page tracks the change request with nobody ticking it
  STAGE        which stack member on that page these facts belong to; one
               watcher runs per change request, so a stacked run needs it or
               every member writes onto the same items
  CHECKLIST_REPO  the checkout of the repository being watched (--repo). every
               poll compares the forge's head with the branch there, and holds
               the check results while the forge lacks the newest local commit;
               reconcile reads commit and implement from it too. defaults to the
               working directory, which is wrong whenever this watcher is run
               from outside the checkout it is watching — nothing is then held,
               the two items stay pending and reconcile still exits 0
  RUN_CHECKLIST  path to run-checklist.py (default ~/.claude/scripts/run-checklist.py)
  QUEUE        the merge queue page's url; every poll rewrites that page from
               the claim refs, so the order stays current while several runs
               join and leave it and nobody is ticking anything. the page is
               the repository's own, shared by every run, and the url is passed
               rather than looked up so a poll costs no extra call
  QUEUE_SCRIPT   path to queue.py (default ~/.claude/tools/merge-queue/queue.py)
  FORGE_TOKEN    path to forge-token.py (default ~/.claude/scripts/forge-token.py);
               when GH_TOKEN and GITHUB_TOKEN are both unset, gh is handed the
               GITHUB_PERSONAL_ACCESS_TOKEN it reads from ~/.secrets, and gh's own
               login is used when that read fails

Smoke test before arming a Monitor:
  MAX_POLLS=1 SLEEP=0 watch.sh <owner> <repo> <pr-number>
EOF
  exit 2
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --checklist)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "POLL ERROR --checklist needs a path" >&2; exit 2; }
      CHECKLIST="$2"
      shift 2
      ;;
    --checklist=*)
      CHECKLIST="${1#*=}"
      [[ -n "$CHECKLIST" ]] || { echo "POLL ERROR --checklist needs a path" >&2; exit 2; }
      shift
      ;;
    --stage)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "POLL ERROR --stage needs an id" >&2; exit 2; }
      STAGE="$2"
      shift 2
      ;;
    --stage=*)
      STAGE="${1#*=}"
      [[ -n "$STAGE" ]] || { echo "POLL ERROR --stage needs an id" >&2; exit 2; }
      shift
      ;;
    --queue)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "POLL ERROR --queue needs a url" >&2; exit 2; }
      QUEUE="$2"
      shift 2
      ;;
    --queue=*)
      QUEUE="${1#*=}"
      [[ -n "$QUEUE" ]] || { echo "POLL ERROR --queue needs a url" >&2; exit 2; }
      shift
      ;;
    --repo)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "POLL ERROR --repo needs a path" >&2; exit 2; }
      CHECKLIST_REPO="$2"
      shift 2
      ;;
    --repo=*)
      CHECKLIST_REPO="${1#*=}"
      [[ -n "$CHECKLIST_REPO" ]] || { echo "POLL ERROR --repo needs a path" >&2; exit 2; }
      shift
      ;;
    *) break ;;
  esac
done

if [[ $# -eq 3 ]]; then
  OWNER="$1"
  REPO="$2"
  PR="$3"
elif [[ $# -ne 0 ]]; then
  usage
fi
[[ -n "$OWNER" && -n "$REPO" && -n "$PR" ]] || usage
[[ "$PR" =~ ^[0-9]+$ ]] || { echo "POLL ERROR pr-number must be numeric, got '$PR'"; exit 2; }
if [[ -n "$QUEUE" && ! "$QUEUE" =~ ^https?:// ]]; then
  echo "POLL ERROR --queue takes the page's http(s) url, got '$QUEUE'" >&2
  exit 2
fi

if ! command -v gh >/dev/null 2>&1; then
  echo "TERMINAL gh is not installed, so this watch cannot see anything"
  exit 1
fi

if [[ -z "${GH_TOKEN:-}${GITHUB_TOKEN:-}" ]] && forge_token="$("$FORGE_TOKEN" GITHUB_PERSONAL_ACCESS_TOKEN 2>/dev/null)"; then
  export GH_TOKEN="$forge_token"
fi

QUERY='query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$number){state merged mergeable mergeStateStatus reviewDecision body headRefName isCrossRepository latestOpinionatedReviews(first:20){nodes{state submittedAt}} reviewThreads(first:100){nodes{isResolved comments(last:1){totalCount nodes{viewerDidAuthor}}}} commits(last:1){nodes{commit{oid committedDate statusCheckRollup{contexts(first:100){nodes{__typename ... on CheckRun{name status conclusion} ... on StatusContext{context state}}}}}}}}}}'

JQ='.data.repository.pullRequest as $pr
| (["PR", ($pr.state // ""), ($pr.merged | tostring), ($pr.reviewDecision // "NONE"),
    ([$pr.reviewThreads.nodes[] | select(.isResolved == false)] | length | tostring),
    ($pr.commits.nodes[0].commit.oid // "unknown"),
    ($pr.mergeable // ""), ($pr.mergeStateStatus // ""),
    ($pr.commits.nodes[0].commit.committedDate // ""),
    (([($pr.latestOpinionatedReviews.nodes // [])[]
       | select(.state == "CHANGES_REQUESTED") | .submittedAt // empty] | max) // ""),
    (($pr.body // "") | @base64), ($pr.headRefName // ""),
    ($pr.isCrossRepository // false | tostring)] | join("\u001f")),
  ($pr.reviewThreads.nodes[] | select(.isResolved == false)
   | ["THREAD", (.comments.totalCount // 0 | tostring),
      (.comments.nodes[0].viewerDidAuthor // false | tostring)] | join("\u001f")),
  (($pr.commits.nodes[0].commit.statusCheckRollup.contexts.nodes // [])[]
   | if .__typename == "CheckRun"
     then ["CHECK", .name, .status, (.conclusion // "")]
     else ["CHECK", .context,
           (if .state == "PENDING" or .state == "EXPECTED"
            then "IN_PROGRESS" else "COMPLETED" end),
           (.state // "")]
     end
   | join("\u001f"))'

SAID=$'\n'
HEAD_KEY=""
SETTLED=""
GREEN_SEEN=""
HOLDING=""
LAST_THREADS=""
ROUND=0
polls=0
errors=0
status=0

say() {
  printf '%s\n' "$1"
}

sync_checklist() {
  [[ -n "$CHECKLIST" ]] || return 0
  local out body_file="" can_merge="${9:-}" merge_status="${10:-}"
  if [[ -n "${8:-}" ]]; then
    body_file="$(mktemp)"
    printf '%s' "$8" | base64 -d > "$body_file" 2>/dev/null || : > "$body_file"
  fi
  if ! out="$("$RUN_CHECKLIST" reconcile "$CHECKLIST" \
      ${STAGE:+--stage "$STAGE"} \
      ${CHECKLIST_REPO:+--repo "$CHECKLIST_REPO"} \
      --state "$1" --merged "$2" --review "$3" --unresolved "$4" \
      ${7:+--checks-pending "$5" --checks-failed "$6" --checks-total "$7"} \
      ${can_merge:+--mergeable "$can_merge"} \
      ${merge_status:+--merge-state "$merge_status"} \
      ${body_file:+--body-file "$body_file"} \
      --publish 2>&1)"; then
    [[ -n "$body_file" ]] && rm -f "$body_file"
    say_once "CHECKLIST ERROR $(printf '%s' "$out" | tr '\n' ' ' | cut -c1-200)"
    return 0
  fi
  [[ -n "$body_file" ]] && rm -f "$body_file"
  case "$out" in
    unchanged:*) return 0 ;;
    *) say "CHECKLIST $(printf '%s' "$out" | head -1 | cut -c1-200)" ;;
  esac
}

sync_queue() {
  [[ -n "$QUEUE" ]] || return 0
  local out code
  out="$("$QUEUE_SCRIPT" publish "$OWNER/$REPO" --page "$QUEUE" 2>&1)"
  code=$?
  if [[ $code -eq 3 ]]; then
    say "QUEUE no artifact store on this machine, so the page cannot be written from here"
    QUEUE=""
    return 0
  fi
  if [[ $code -ne 0 ]]; then
    say_once "QUEUE ERROR $(printf '%s' "$out" | tr '\n' ' ' | cut -c1-200)"
    return 0
  fi
  case "$out" in
    ""|unchanged:*) return 0 ;;
    *) say "QUEUE $(printf '%s' "$out" | head -1 | cut -c1-200)" ;;
  esac
}

say_once() {
  local key="$HEAD_KEY|$1"
  [[ "$SAID" == *$'\n'"$key"$'\n'* ]] && return 0
  SAID+="$key"$'\n'
  say "$1"
}

still_running() {
  [[ "$1" != COMPLETED ]]
}

benign_conclusion() {
  case "$1" in
    SUCCESS|NEUTRAL|SKIPPED) return 0 ;;
    *) return 1 ;;
  esac
}

answered_by_run() {
  local comments="$1" last_is_ours="$2"
  [[ "$comments" -gt 1 && "$last_is_ours" == "true" ]]
}

verdict_predates_head() {
  local head_at="${1//[^0-9]/}" blocked_at="${2//[^0-9]/}"
  [[ -n "$head_at" && -n "$blocked_at" ]] || return 1
  [[ "${#head_at}" -eq "${#blocked_at}" ]] || return 1
  [[ "${head_at:0:14}" -gt "$(date -u +%Y%m%d%H%M%S)" ]] && return 1
  [[ "$blocked_at" -lt "$head_at" ]]
}

local_tip_past() {
  local repo="${CHECKLIST_REPO:-.}" tip base
  tip="$(git -C "$repo" rev-parse --verify --quiet "refs/heads/$2" 2>/dev/null)" || return 1
  base="$(GIT_NO_LAZY_FETCH=1 git -C "$repo" merge-base "$tip" "$1" 2>/dev/null)" || return 1
  [[ "$base" != "$tip" ]] && printf '%s' "${tip:0:7}"
}

poll() {
  local raw stderr_file status
  stderr_file="$(mktemp)"
  raw="$(gh api graphql \
    -f query="$QUERY" \
    -F owner="$OWNER" -F repo="$REPO" -F number="$PR" \
    --jq "$JQ" 2>"$stderr_file")"
  status=$?
  if [[ $status -ne 0 ]]; then
    say "POLL ERROR gh exit=$status $(tr '\n' ' ' < "$stderr_file" | cut -c1-200)"
    rm -f "$stderr_file"
    return 1
  fi
  rm -f "$stderr_file"
  if [[ -z "$raw" ]]; then
    say "POLL ERROR gh returned no bytes, which is not an empty result"
    return 1
  fi

  local pending=0 failed=() checks=0 names=""
  local state merged decision unresolved head mergeable merge_state head_at blocked_at body64 branch fork
  IFS=$'\037' read -r _ state merged decision unresolved head mergeable merge_state \
    head_at blocked_at body64 branch fork <<<"$(head -1 <<<"$raw")"

  if [[ -z "$state" || -z "$merged" ]]; then
    say "POLL ERROR the response carried no pull-request state, so $OWNER/$REPO#$PR may not exist"
    return 1
  fi

  local restarted=0 held="" green_before="$GREEN_SEEN"
  GREEN_SEEN=""
  if [[ "$fork" != "true" ]] && held="$(local_tip_past "$head" "$branch")"; then
    mergeable=""
    merge_state=""
    raw="$(grep -v '^CHECK' <<<"$raw")"
  elif [[ -n "$HOLDING" ]]; then
    ROUND=$((ROUND + 1))
  fi
  HOLDING="$held"
  while IFS=$'\037' read -r kind _ phase _; do
    [[ "$kind" == "CHECK" ]] || continue
    still_running "$phase" && restarted=1
  done <<<"$raw"
  if [[ "$SETTLED" == "$head" && $restarted -eq 1 ]]; then
    ROUND=$((ROUND + 1))
    SETTLED=""
  fi
  HEAD_KEY="$head#$ROUND"

  say_once "STATUS state=$state merged=$merged review=$decision head=${head:0:7}"
  case "$mergeable" in
    CONFLICTING)
      say_once "MERGE conflicting with the base, so no checks will arrive on this head until the base is merged in or the branch is rebased" ;;
    *)
      [[ "$merge_state" == "BEHIND" ]] && say_once "MERGE behind the base, so the forge will refuse the merge until the base is merged in" ;;
  esac
  if [[ "$decision" == "CHANGES_REQUESTED" ]] \
     && verdict_predates_head "${head_at:-}" "${blocked_at:-}"; then
    say_once "REVIEW decision=$decision carried forward from before this head existed, so no verdict has been submitted against it — read the finding itself rather than the verdict"
  elif [[ "$decision" != "NONE" ]]; then
    say_once "REVIEW decision=$decision"
  fi
  while IFS=$'\037' read -r kind a b; do
    [[ "$kind" == "THREAD" ]] || continue
    answered_by_run "$a" "$b" && unresolved=$((unresolved - 1))
  done <<<"$raw"
  if [[ "$LAST_THREADS" != "$HEAD_KEY|${unresolved:-0}" ]]; then
    LAST_THREADS="$HEAD_KEY|${unresolved:-0}"
    [[ "${unresolved:-0}" != "0" ]] && say "THREADS unresolved=$unresolved"
  fi

  while IFS=$'\037' read -r kind a b c; do
    [[ "$kind" == "CHECK" ]] || continue
    checks=$((checks + 1))
    names+="$a"$'\n'
    if still_running "$b"; then
      pending=$((pending + 1))
    else
      say_once "CHECK $a ${c:-NO_CONCLUSION}"
      benign_conclusion "$c" || failed+=("$a (${c:-NO_CONCLUSION})")
    fi
  done <<<"$raw"

  if [[ "$merged" == "true" ]]; then
    sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "$pending" "${#failed[@]}" "$checks" "${body64:-}" "$mergeable" "$merge_state"
    say "TERMINAL merged"
    return 0
  fi
  if [[ "$state" == "CLOSED" ]]; then
    sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "$pending" "${#failed[@]}" "$checks" "${body64:-}" "$mergeable" "$merge_state"
    say "TERMINAL closed without merging"
    return 0
  fi
  if [[ $checks -eq 0 ]]; then
    sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "$pending" "${#failed[@]}" "$checks" "${body64:-}" "$mergeable" "$merge_state"
    if [[ -n "$held" ]]; then
      say_once "CHECKS held: the forge answers for head ${head:0:7} but the local branch is at $held, so no check result counts for that commit yet"
    else
      say_once "CHECKS none reported yet"
    fi
    return 2
  fi
  if [[ $pending -gt 0 ]]; then
    sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "$pending" "${#failed[@]}" "$checks" "${body64:-}" "$mergeable" "$merge_state"
    say_once "WAITING $pending of $checks check(s) still running"
    return 2
  fi
  if [[ ${#failed[@]} -eq 0 ]]; then
    GREEN_SEEN="$HEAD_KEY|$(sort <<<"$names")"
    if [[ "$green_before" != "$GREEN_SEEN" ]]; then
      sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "" "" "" "${body64:-}" "$mergeable" "$merge_state"
      say_once "WAITING all $checks registered check(s) are green, so one more poll must find no new check"
      return 2
    fi
  fi
  sync_checklist "$state" "$merged" "$decision" "${unresolved:-0}" "$pending" "${#failed[@]}" "$checks" "${body64:-}" "$mergeable" "$merge_state"

  if [[ ${#failed[@]} -gt 0 ]]; then
    say_once "CHECKS finished with failures: ${failed[*]}"
  else
    say_once "CHECKS all $checks check(s) complete and green"
  fi
  SETTLED="$head"
  return 2
}

while :; do
  polls=$((polls + 1))
  poll
  status=$?
  sync_queue
  case $status in
    0) exit 0 ;;
    1) errors=$((errors + 1)) ;;
    *) errors=0 ;;
  esac
  if [[ $errors -ge $MAX_ERRORS ]]; then
    say "TERMINAL $errors consecutive failed polls, so this watch cannot see — giving up"
    exit 1
  fi
  if [[ $MAX_POLLS -gt 0 && $polls -ge $MAX_POLLS ]]; then
    say "TERMINAL poll budget reached after $polls poll(s)"
    exit 0
  fi
  sleep "$SLEEP"
done
