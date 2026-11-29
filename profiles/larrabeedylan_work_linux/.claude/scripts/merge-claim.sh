#!/usr/bin/env bash
set -uo pipefail

usage() {
    cat <<'USAGE'
usage: merge-claim.sh <command> [args...]

Serializes merges across machines with git refs. Two refs, one job each:

  refs/claims/<ns>/q/<epoch>-<pr>   one per run that is ready to merge. Orders
                                    the queue, so a run that asked first goes
                                    first and its wait is bounded.
  refs/claims/<ns>/holder           exactly one name, so creating it is an
                                    atomic compare-and-swap. This is the mutex.

A ref push with an empty --force-with-lease means "this ref must not exist",
which the server answers atomically. A plain push is NOT a mutex: a contender
whose sha descends from the holder's takes the ref by fast-forward.

commands:
  enqueue  <remote> <ns> <pr> <sha>        join the queue, or report the place
                                           already held                   json
  queue    <remote> <ns>                   every entry, in order            ndjson
  acquire  <remote> <ns> <pr> <sha>        take the mutex, only when first  json
  release  <remote> <ns> <pr> <sha>        drop the mutex and the entry     json
  prune    <remote> <ns> <ttl_seconds>     drop entries past the ttl, and an
                                           orphaned holder                 ndjson
  help                                     this text                        text

output shape:
  json    exactly one JSON object
  ndjson  one JSON object per line, zero or more
  text    plain lines, not JSON

Judge a call by its exit status. acquire exits 0 only when the mutex is held by
this change request; every other outcome exits 1 with a reason.

enqueue and acquire are separate on purpose. A run joins the queue when it is
ready to merge, and it acquires only once it is first. Leaving the merge gate
for a review round releases both, so a change request under review is never in
the queue and cannot block one that is ready.
USAGE
}

emit() { printf '%s\n' "$1"; }

jstr() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

q_prefix() { printf 'refs/claims/%s/q' "$1"; }

holder_ref() { printf 'refs/claims/%s/holder' "$1"; }

list_queue() {
    local remote=$1 ns=$2 pfx
    pfx=$(q_prefix "$ns")
    git ls-remote "$remote" "$pfx/*" 2>/dev/null \
        | awk -v pfx="$pfx/" '
            {
                ref = $2
                sub("^" pfx, "", ref)
                split(ref, part, "-")
                if (part[1] == "" || part[2] == "") next
                print part[1] " " part[2] " " $1
            }' \
        | sort -k1,1n -k2,2n
}

entry_for() {
    local remote=$1 ns=$2 pr=$3
    list_queue "$remote" "$ns" | awk -v pr="$pr" '$2 == pr { print; exit }'
}

read_holder() {
    local remote=$1 ns=$2
    git ls-remote "$remote" "$(holder_ref "$ns")" 2>/dev/null | awk '{ print $1; exit }'
}

cmd_enqueue() {
    local remote=$1 ns=$2 pr=$3 sha=$4 existing epoch ref pos depth
    existing=$(entry_for "$remote" "$ns" "$pr")
    if [ -n "$existing" ]; then
        epoch=$(printf '%s' "$existing" | awk '{ print $1 }')
    else
        epoch=$(date +%s)
        ref="$(q_prefix "$ns")/${epoch}-${pr}"
        if ! git push "$remote" "$sha:$ref" --force-with-lease="$ref:" \
                >/dev/null 2>&1; then
            emit "{\"pr\":$pr,\"enqueued\":false,\"error\":\"could not create $(jstr "$ref")\"}"
            return 1
        fi
    fi
    pos=$(list_queue "$remote" "$ns" | awk -v pr="$pr" '$2 == pr { print NR; exit }')
    depth=$(list_queue "$remote" "$ns" | awk 'END { print NR + 0 }')
    if [ -z "$pos" ]; then
        emit "{\"pr\":$pr,\"enqueued\":false,\"error\":\"the entry was written but the queue does not list it\"}"
        return 1
    fi
    emit "{\"pr\":$pr,\"enqueued\":true,\"epoch\":$epoch,\"position\":$pos,\"depth\":$depth,\"first\":$([ "$pos" -eq 1 ] && echo true || echo false)}"
}

cmd_queue() {
    local remote=$1 ns=$2 holder n=0
    holder=$(read_holder "$remote" "$ns")
    while read -r epoch pr sha; do
        [ -z "$epoch" ] && continue
        n=$((n + 1))
        emit "{\"position\":$n,\"pr\":$pr,\"epoch\":$epoch,\"sha\":\"$sha\",\"holding\":$([ "$sha" = "$holder" ] && echo true || echo false)}"
    done < <(list_queue "$remote" "$ns")
    if [ -n "$holder" ] && [ "$n" -eq 0 ]; then
        emit "{\"position\":0,\"pr\":null,\"epoch\":null,\"sha\":\"$holder\",\"holding\":true,\"orphaned\":true}"
    fi
}

cmd_acquire() {
    local remote=$1 ns=$2 pr=$3 sha=$4 first ref
    first=$(list_queue "$remote" "$ns" | awk 'NR == 1 { print $2; exit }')
    if [ -z "$first" ]; then
        emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"this change request is not in the queue; enqueue first\"}"
        return 1
    fi
    if [ "$first" != "$pr" ]; then
        emit "{\"pr\":$pr,\"acquired\":false,\"first\":$first,\"error\":\"PR $first is ahead in the queue\"}"
        return 1
    fi
    ref=$(holder_ref "$ns")
    if ! git push "$remote" "$sha:$ref" --force-with-lease="$ref:" >/dev/null 2>&1; then
        emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"another run holds the mutex\"}"
        return 1
    fi
    emit "{\"pr\":$pr,\"acquired\":true,\"sha\":\"$sha\"}"
}

cmd_release() {
    local remote=$1 ns=$2 pr=$3 sha=$4 ref entry dropped=false
    ref=$(holder_ref "$ns")
    if git push "$remote" --delete "$ref" --force-with-lease="$ref:$sha" \
            >/dev/null 2>&1; then
        dropped=true
    fi
    entry=$(entry_for "$remote" "$ns" "$pr")
    if [ -n "$entry" ]; then
        local epoch
        epoch=$(printf '%s' "$entry" | awk '{ print $1 }')
        git push "$remote" --delete "$(q_prefix "$ns")/${epoch}-${pr}" \
            >/dev/null 2>&1
    fi
    emit "{\"pr\":$pr,\"released\":true,\"held_mutex\":$dropped}"
}

cmd_prune() {
    local remote=$1 ns=$2 ttl=$3 now holder matched=false
    now=$(date +%s)
    holder=$(read_holder "$remote" "$ns")
    while read -r epoch pr sha; do
        [ -z "$epoch" ] && continue
        [ "$sha" = "$holder" ] && matched=true
        if [ $((now - epoch)) -gt "$ttl" ]; then
            if git push "$remote" --delete "$(q_prefix "$ns")/${epoch}-${pr}" \
                    >/dev/null 2>&1; then
                emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$((now - epoch)),\"pruned\":true}"
            else
                emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$((now - epoch)),\"pruned\":false}"
            fi
        fi
    done < <(list_queue "$remote" "$ns")
    if [ -n "$holder" ] && [ "$matched" = false ]; then
        local ref
        ref=$(holder_ref "$ns")
        if git push "$remote" --delete "$ref" \
                --force-with-lease="$ref:$holder" >/dev/null 2>&1; then
            emit "{\"pr\":null,\"sha\":\"$holder\",\"orphaned_holder\":true,\"pruned\":true}"
        else
            emit "{\"pr\":null,\"sha\":\"$holder\",\"orphaned_holder\":true,\"pruned\":false}"
        fi
    fi
}

main() {
    local cmd=${1:-help}
    shift || true
    case "$cmd" in
        help|-h|--help) usage ;;
        enqueue)
            [ $# -ge 4 ] || { usage; exit 2; }
            cmd_enqueue "$1" "$2" "$3" "$4" ;;
        queue)
            [ $# -ge 2 ] || { usage; exit 2; }
            cmd_queue "$1" "$2" ;;
        acquire)
            [ $# -ge 4 ] || { usage; exit 2; }
            cmd_acquire "$1" "$2" "$3" "$4" ;;
        release)
            [ $# -ge 4 ] || { usage; exit 2; }
            cmd_release "$1" "$2" "$3" "$4" ;;
        prune)
            [ $# -ge 3 ] || { usage; exit 2; }
            cmd_prune "$1" "$2" "$3" ;;
        *)
            printf 'unknown command: %s\n\n' "$cmd" >&2
            usage >&2
            exit 2 ;;
    esac
}

main "$@"
