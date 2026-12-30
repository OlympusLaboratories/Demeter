#!/usr/bin/env bash
set -uo pipefail

usage() {
    cat <<'USAGE'
usage: merge-claim.sh <command> [args...]

Serializes merges across machines with git refs. Two refs, one job each:

  refs/claims/<ns>/q/<epoch>-<pr>   one per run that is ready to merge. Orders
                                    the queue, so a run that asked first goes
                                    first and its wait is bounded. Its VALUE is
                                    a tag object made from the change request
                                    number and the run's head at enqueue, written
                                    once and never moved.
  refs/claims/<ns>/holder           one fixed name, so creating it is an atomic
                                    compare-and-swap. This is the mutex. Its
                                    value is the holder's QUEUE ENTRY sha, not
                                    the holder's head.

A ref push with an empty --force-with-lease means "this ref must not exist",
which the server answers atomically. A plain push is NOT a mutex: a contender
whose sha descends from the holder's takes the ref by fast-forward.

A queue entry is a tag object rather than the bare head because two change
requests can have one head commit. With the head as the value, the second
acquire pushed the value the holder ref already had, git answered "Everything
up-to-date" without reading the lease, and both runs held the mutex. The tag
names the change request, so two change requests never share a value. It leaves
the epoch out on purpose: when two runs enqueue one change request at one head,
the later entry is deleted as the duplicate, and the entry that stays must still
match a holder made from the other. queue prints the head under the tag as sha.

The holder ref carries the queue entry's sha rather than the run's head, and
acquire and release take no sha at all - they derive it. A run's head MOVES
between acquire and release, because the merge sequence fetches the base,
merges it and pushes; keying the mutex on the head therefore stranded it on
every contended run while reporting success.

Invariant: a live holder always has its own queue entry. acquire refuses
without one, release drops the holder before the entry, and prune never ages
out the holder's entry. So a holder ref matching no entry is genuinely
abandoned.

The ordering key is each machine's own clock, so a skewed clock costs FAIRNESS
and never safety. Exclusivity comes from the holder ref, which one run creates
or does not: a run that jumps the line still cannot acquire while another holds
the mutex, because that push is a compare-and-swap against the ref rather than a
comparison of timestamps. What skew can do is reorder runs that are waiting.
Second granularity is deliberate for the same reason - an equal timestamp breaks
on the lower change request number, which is unique and computed identically
everywhere.

commands:
  enqueue  <remote> <ns> <pr> <sha>     join the queue, or report the place
                                        already held                      json
  queue    <remote> <ns>                every entry, in order           ndjson
  acquire  <remote> <ns> <pr>           take the mutex, only when first    json
  release  <remote> <ns> <pr>           drop the mutex and the entry       json
  prune    <remote> <ns> <ttl_seconds>  drop entries past the ttl, and an
                                        abandoned holder                 ndjson
  help                                  this text                         text

output shape:
  json    exactly one JSON object
  ndjson  one JSON object per line, zero or more
  text    plain lines, not JSON

Judge a call by its exit status. acquire exits 0 only when the mutex is held by
this change request, and release exits non-zero when it could not drop a mutex
this change request holds - the state that wedges every later merge. When the
holder push fails, acquire reads the holder ref: it names another run only when
that read shows one, and gives git's own message otherwise.

enqueue and acquire are separate on purpose. A run joins the queue when it is
ready to merge, and it acquires only once it is first. Leaving the merge gate
for a review round releases both, so a change request under review is not in
the queue and cannot block one that is ready. The exception is a run that has
applied infrastructure from its branch: it keeps both until the change merges or
is closed.
USAGE
}

emit() { printf '%s\n' "$1"; }

json_text() {
    printf '%s' "$1" | LC_ALL=C tr -c '[:print:]' ' ' | sed 's/[\\"]/\\&/g'
}

q_prefix() { printf 'refs/claims/%s/q' "$1"; }

holder_ref() { printf 'refs/claims/%s/holder' "$1"; }

bad_arg() {
    emit "{\"error\":\"$1\"}"
    exit 2
}

check_ns() {
    case "$1" in
        '' | *[!A-Za-z0-9._-]* ) bad_arg 'ns must be one path component of letters, digits, dot, underscore or dash' ;;
    esac
}

check_pr() {
    case "$1" in
        '' | *[!0-9]* ) bad_arg 'pr must be digits only' ;;
    esac
}

check_sha() {
    case "$1" in
        *[!0-9a-fA-F]* ) bad_arg 'sha must be hexadecimal' ;;
    esac
    [ ${#1} -ge 7 ] || bad_arg 'sha must be at least 7 hexadecimal characters'
}

check_ttl() {
    case "$1" in
        '' | *[!0-9]* ) bad_arg 'ttl_seconds must be digits only' ;;
    esac
}

QUEUE=
read_queue() {
    local remote=$1 ns=$2 pfx raw status
    pfx=$(q_prefix "$ns")
    raw=$(git ls-remote "$remote" "$pfx/*")
    status=$?
    if [ $status -ne 0 ]; then
        return 1
    fi
    QUEUE=$(printf '%s\n' "$raw" \
        | awk -v pfx="$pfx/" '
            $2 ~ "^" pfx {
                ref = $2
                sub("^" pfx, "", ref)
                peeled = (substr(ref, length(ref) - 2) == "^{}")
                if (peeled) ref = substr(ref, 1, length(ref) - 3)
                n = index(ref, "-")
                if (n < 2) next
                epoch = substr(ref, 1, n - 1)
                pr = substr(ref, n + 1)
                if (epoch !~ /^[0-9]+$/ || pr !~ /^[0-9]+$/) next
                head[epoch " " pr] = $1
                if (!peeled) entry[epoch " " pr] = $1
            }
            END { for (k in entry) print k " " entry[k] " " head[k] }' \
        | sort -k1,1n -k2,2n)
    return 0
}

make_entry() {
    local sha=$1 pr=$2
    printf 'object %s\ntype commit\ntag %s\ntagger merge-claim <merge-claim@invalid> 0 +0000\n\n' \
        "$(git rev-parse "$sha^{commit}")" "$pr" | git mktag
}

queue_unreadable() {
    emit "{\"error\":\"could not read the queue from the remote; refusing to act on an unreadable queue\"}"
}

entry_sha_for() {
    printf '%s\n' "$QUEUE" | awk -v pr="$2" '$2 == pr { print $3; exit }'
}

entry_epoch_for() {
    printf '%s\n' "$QUEUE" | awk -v pr="$2" '$2 == pr { print $1; exit }'
}

entry_count_for() {
    printf '%s\n' "$QUEUE" | awk -v pr="$2" '$2 == pr { n++ } END { print n + 0 }'
}

queue_depth() {
    printf '%s\n' "$QUEUE" | awk 'NF { n++ } END { print n + 0 }'
}

queue_position_for() {
    printf '%s\n' "$QUEUE" | awk -v pr="$2" 'NF { n++; if ($2 == pr) { print n; exit } }'
}

queue_first_pr() {
    printf '%s\n' "$QUEUE" | awk 'NF { print $2; exit }'
}

holder_listed() {
    printf '%s\n' "$QUEUE" | awk -v h="$1" '$3 == h { print 1; exit }'
}

reread_if_unlisted() {
    local remote=$1 ns=$2 holder=$3
    [ -n "$holder" ] || return 0
    [ -z "$(holder_listed "$holder")" ] || return 0
    read_queue "$remote" "$ns"
}

read_holder() {
    local remote=$1 ref out status
    ref=$(holder_ref "$2")
    out=$(git ls-remote "$remote" "$ref" "$ref^{}")
    status=$?
    [ $status -ne 0 ] && return 1
    printf '%s' "$out" | awk -v ref="$ref" '
        $2 == ref { holder = head = $1 }
        $2 == ref "^{}" { head = $1 }
        END { if (holder != "") print holder " " head }'
    return 0
}

cmd_enqueue() {
    local remote=$1 ns=$2 pr=$3 sha=$4 epoch ref entry pos depth extra
    check_ns "$ns"; check_pr "$pr"; check_sha "$sha"
    read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
    epoch=$(entry_epoch_for "$QUEUE" "$pr")
    if [ -z "$epoch" ]; then
        epoch=$(date +%s)
        ref="$(q_prefix "$ns")/${epoch}-${pr}"
        if ! entry=$(make_entry "$sha" "$pr" 2>/dev/null) \
                || ! git push "$remote" "$entry:$ref" --force-with-lease="$ref:" \
                >/dev/null 2>&1; then
            emit "{\"pr\":$pr,\"enqueued\":false,\"error\":\"could not create this run's queue entry\"}"
            return 1
        fi
        read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
        extra=$(entry_count_for "$QUEUE" "$pr")
        while [ "$extra" -gt 1 ]; do
            local newest
            newest=$(printf '%s\n' "$QUEUE" | awk -v pr="$pr" '$2 == pr { e = $1 } END { print e }')
            [ "$newest" = "$epoch" ] && break
            git push "$remote" --delete "$(q_prefix "$ns")/${newest}-${pr}" \
                >/dev/null 2>&1
            read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
            extra=$(entry_count_for "$QUEUE" "$pr")
        done
        epoch=$(entry_epoch_for "$QUEUE" "$pr")
    fi
    pos=$(queue_position_for "$QUEUE" "$pr")
    depth=$(queue_depth "$QUEUE")
    if [ -z "$pos" ]; then
        emit "{\"pr\":$pr,\"enqueued\":false,\"error\":\"the entry was written but the queue does not list it\"}"
        return 1
    fi
    emit "{\"pr\":$pr,\"enqueued\":true,\"epoch\":$epoch,\"position\":$pos,\"depth\":$depth,\"first\":$([ "$pos" -eq 1 ] && echo true || echo false)}"
}

cmd_queue() {
    local remote=$1 ns=$2 holder holder_head n=0 epoch pr entry head
    check_ns "$ns"
    read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
    holder=$(read_holder "$remote" "$ns") || { queue_unreadable; return 1; }
    holder_head=${holder#* }
    holder=${holder% *}
    reread_if_unlisted "$remote" "$ns" "$holder" || { queue_unreadable; return 1; }
    while read -r epoch pr entry head; do
        [ -z "$epoch" ] && continue
        n=$((n + 1))
        emit "{\"position\":$n,\"pr\":$pr,\"epoch\":$epoch,\"sha\":\"$head\",\"holding\":$([ -n "$holder" ] && [ "$entry" = "$holder" ] && echo true || echo false)}"
    done <<EOF
$QUEUE
EOF
    if [ -n "$holder" ] && [ -z "$(holder_listed "$holder")" ]; then
        emit "{\"position\":0,\"pr\":null,\"epoch\":null,\"sha\":\"$holder_head\",\"holding\":true,\"abandoned\":true}"
    fi
}

cmd_acquire() {
    local remote=$1 ns=$2 pr=$3 first ref entry holder fetch_output push_output
    check_ns "$ns"; check_pr "$pr"
    read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
    entry=$(entry_sha_for "$QUEUE" "$pr")
    if [ -z "$entry" ]; then
        emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"this change request is not in the queue; enqueue first\"}"
        return 1
    fi
    first=$(queue_first_pr "$QUEUE")
    if [ "$first" != "$pr" ]; then
        emit "{\"pr\":$pr,\"acquired\":false,\"first\":$first,\"error\":\"another change request is ahead in the queue\"}"
        return 1
    fi
    if ! git cat-file -e "$entry" 2>/dev/null \
            && ! fetch_output=$(git fetch -q --no-write-fetch-head "$remote" \
                "$(q_prefix "$ns")/$(entry_epoch_for "$QUEUE" "$pr")-$pr" 2>&1); then
        emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"could not create the holder ref, because this run's queue entry could not be fetched: $(json_text "$fetch_output")\"}"
        return 1
    fi
    ref=$(holder_ref "$ns")
    if ! push_output=$(git push "$remote" "$entry:$ref" \
            --force-with-lease="$ref:" 2>&1 >/dev/null); then
        holder=$(read_holder "$remote" "$ns")
        holder=${holder% *}
        if [ -n "$holder" ] && [ "$holder" != "$entry" ]; then
            emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"another run holds the mutex\"}"
        else
            emit "{\"pr\":$pr,\"acquired\":false,\"error\":\"could not create the holder ref: $(json_text "$push_output")\"}"
        fi
        return 1
    fi
    emit "{\"pr\":$pr,\"acquired\":true,\"sha\":\"$entry\"}"
}

cmd_release() {
    local remote=$1 ns=$2 pr=$3 ref entry epoch holder held=false dropped=false
    check_ns "$ns"; check_pr "$pr"
    read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
    holder=$(read_holder "$remote" "$ns") || { queue_unreadable; return 1; }
    holder=${holder% *}
    entry=$(entry_sha_for "$QUEUE" "$pr")
    epoch=$(entry_epoch_for "$QUEUE" "$pr")
    ref=$(holder_ref "$ns")
    if [ -n "$entry" ] && [ -n "$holder" ] && [ "$entry" = "$holder" ]; then
        held=true
        if git push "$remote" --delete "$ref" \
                --force-with-lease="$ref:$entry" >/dev/null 2>&1; then
            dropped=true
        fi
    fi
    if [ -n "$epoch" ]; then
        git push "$remote" --delete "$(q_prefix "$ns")/${epoch}-${pr}" \
            >/dev/null 2>&1
    fi
    if [ "$held" = true ] && [ "$dropped" = false ]; then
        emit "{\"pr\":$pr,\"released\":false,\"held_mutex\":true,\"error\":\"this change request holds the mutex and it could not be dropped; every later merge waits until it is\"}"
        return 1
    fi
    emit "{\"pr\":$pr,\"released\":true,\"held_mutex\":$held}"
}

cmd_prune() {
    local remote=$1 ns=$2 ttl=$3 now holder holder_head epoch pr entry age ref
    check_ns "$ns"; check_ttl "$ttl"
    now=$(date +%s)
    read_queue "$remote" "$ns" || { queue_unreadable; return 1; }
    holder=$(read_holder "$remote" "$ns") || { queue_unreadable; return 1; }
    holder_head=${holder#* }
    holder=${holder% *}
    reread_if_unlisted "$remote" "$ns" "$holder" || { queue_unreadable; return 1; }
    while read -r epoch pr entry _; do
        [ -z "$epoch" ] && continue
        age=$((now - epoch))
        [ "$age" -gt "$ttl" ] || continue
        if [ -n "$holder" ] && [ "$entry" = "$holder" ]; then
            ref=$(holder_ref "$ns")
            if git push "$remote" --delete "$ref" \
                    --force-with-lease="$ref:$holder" >/dev/null 2>&1; then
                git push "$remote" --delete "$(q_prefix "$ns")/${epoch}-${pr}" \
                    >/dev/null 2>&1
                emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$age,\"was_holder\":true,\"pruned\":true}"
            else
                emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$age,\"was_holder\":true,\"pruned\":false}"
            fi
            continue
        fi
        if git push "$remote" --delete "$(q_prefix "$ns")/${epoch}-${pr}" \
                >/dev/null 2>&1; then
            emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$age,\"was_holder\":false,\"pruned\":true}"
        else
            emit "{\"pr\":$pr,\"epoch\":$epoch,\"age\":$age,\"was_holder\":false,\"pruned\":false}"
        fi
    done <<EOF
$QUEUE
EOF
    if [ -n "$holder" ] && [ -z "$(holder_listed "$holder")" ]; then
        ref=$(holder_ref "$ns")
        if git push "$remote" --delete "$ref" \
                --force-with-lease="$ref:$holder" >/dev/null 2>&1; then
            emit "{\"pr\":null,\"sha\":\"$holder_head\",\"abandoned_holder\":true,\"pruned\":true}"
        else
            emit "{\"pr\":null,\"sha\":\"$holder_head\",\"abandoned_holder\":true,\"pruned\":false}"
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
            [ $# -ge 3 ] || { usage; exit 2; }
            cmd_acquire "$1" "$2" "$3" ;;
        release)
            [ $# -ge 3 ] || { usage; exit 2; }
            cmd_release "$1" "$2" "$3" ;;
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
