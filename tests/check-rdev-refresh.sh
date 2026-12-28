#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$REPO_DIR/tools/rdev-bootstrap/bootstrap.sh"

rules() {
  cat <<'RULES'
check-rdev-refresh drives the --refresh and --refresh-run modes of
tools/rdev-bootstrap/bootstrap.sh with real git against a planted bare origin
and a clone under a scratch HOME. mise, setsid and timeout are stubs, the
installer is the planted rdev.yaml postCreate, and the start key is read from
planted boot_id and stat files. It asserts:

  1. a clean checkout fast-forwards to origin and the installer runs the new
     postCreate
  2. a local edit to a file origin did not change survives the fast-forward
  3. a local edit to a file origin changed, in lines origin did not touch, is
     re-applied on top of origin, leaving no parked ref
  4. a local edit that conflicts with origin leaves the checkout clean on
     origin with no conflict markers, parks the edit under refs/rdev-refresh/
     intact, and names the ref and the restore command; the next refresh
     names it again
  5. when the local edits cannot be saved under a ref, nothing is reset or
     moved, and it is reported
  6. a settings file edited through a symlink outside the checkout, as an
     editor does, is updated and keeps the edit
  7. an untracked file at a path origin adds is not overwritten and is
     reported, and any other refused fast-forward is reported too
  8. local commits on the default branch are rebased onto origin; when they
     conflict the rebase is aborted, the checkout is left as it was and the
     conflict is reported
  9. a checkout on another branch, on a detached HEAD, or with an unreachable
     origin is not moved and is reported, and the installer still runs
 10. no case writes to the shared stash stack, and every case that keeps a
     local edit keeps it byte for byte
 11. an rdev.yaml with no postCreate, and an installer that fails, are each
     reported
 12. the refresh runs once per start key: again for a new PID 1 start time
     or a new boot id, never twice for the same key
 13. a run killed before it ends records no key, so the next trigger runs it
     again
 14. while another run holds the lock, the trigger says it is still running,
     a second run and the bootstrap install nothing, and the bootstrap
     records Demeter as failed so it retries
 15. a first bootstrap records the key, so the same start does not refresh

The last two read this repository's own files rather than a planted tree:

 16. rdev.yaml carries the postStart line that runs
     tools/rdev-bootstrap/bootstrap.sh --refresh, and still carries its
     postCreate line
 17. every profile whose .zshrc.local runs the rdev bootstrap calls --refresh
     only on a line gated on Demeter.done, reported per file; the profiles
     come from profile_discovery.names(), and finding no such file is an error

Off Linux it prints a skip, asserts nothing and exits 0, because the bootstrap
runs only on the Linux rdev box and calls flock.
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-rdev-refresh.sh [rules]" >&2; exit 2 ;;
esac

if [[ "$(uname -s)" != Linux ]]; then
  echo "  skip — the rdev bootstrap runs only on Linux"
  exit 0
fi

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com

FAIL=0
check() {
  if [[ "$2" == ok ]]; then
    echo "  ok   — $1"
  else
    echo "  FAIL — $1"
    FAIL=1
  fi
}

bin="$scratch/bin"
mkdir -p "$bin"
printf '#!/bin/sh\n[ "$1" = exec ] || exit 0\nfor f; do :; done\nsed -n "s/^postCreate: //p" "$f"\n' >"$bin/mise"
printf '#!/bin/sh\n[ "$1" = -f ] && shift\nexec "$@"\n' >"$bin/setsid"
printf '#!/bin/sh\nshift\nexec "$@"\n' >"$bin/timeout"
chmod +x "$bin/mise" "$bin/setsid" "$bin/timeout"

set_boot() {
  local c="$scratch/$1"
  echo "$2" >"$c/boot_id"
  printf '1 (init) S%s %s 0\n' "$(printf ' 0%.0s' {4..21})" "$3" >"$c/stat"
}

seed_commit() {
  local c="$scratch/$1" msg="$2"
  git -C "$c/seed" add -A
  git -C "$c/seed" commit -qm "$msg"
  git -C "$c/seed" push -q origin main
}

plant() {
  local c="$scratch/$1" up="${2:-postCreate: echo v2 >>\"\$RAN\"}"
  mkdir -p "$c/home"
  git init -q --bare -b main "$c/origin.git"
  git init -q -b main "$c/seed"
  git -C "$c/seed" remote add origin "$c/origin.git"
  echo 'postCreate: echo v1 >>"$RAN"' >"$c/seed/rdev.yaml"
  printf '%s\n' 1 2 3 4 5 6 7 8 9 10 >"$c/seed/f"
  echo base >"$c/seed/g"
  mkdir -p "$c/seed/vscode"
  printf '{\n  "editor.fontSize": 13,\n  "a": 1,\n  "b": 2,\n  "c": 3,\n  "workbench.colorTheme": "Light"\n}\n' >"$c/seed/vscode/settings.json"
  seed_commit "$1" base
  git clone -q "$c/origin.git" "$c/home/Demeter"
  echo "$up" >"$c/seed/rdev.yaml"
  sed -i 's/^1$/one-upstream/' "$c/seed/f"
  sed -i 's/"editor.fontSize": 13/"editor.fontSize": 14/' "$c/seed/vscode/settings.json"
  seed_commit "$1" upstream
  set_boot "$1" boot-a 100
  : >"$c/ran"
}

run() {
  local c="$scratch/$1"
  shift
  env -i PATH="$bin:/usr/bin:/bin" HOME="$c/home" RAN="$c/ran" \
    GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@example.com \
    GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@example.com \
    RDEV_BOOTSTRAP_BOOT_ID="$c/boot_id" RDEV_BOOTSTRAP_INIT_STAT="$c/stat" \
    RDEV_BOOTSTRAP_MIN_CPUS="${MIN_CPUS:-4}" \
    "$SCRIPT" "$@" >"$c/out" 2>&1
}

demeter() { git -C "$scratch/$1/home/Demeter" "${@:2}"; }
origin_tip() { git -C "$scratch/$1/origin.git" rev-parse main; }
problems() { cat "$scratch/$1/home/.rdev-bootstrap/refresh-failed" 2>/dev/null; }
ran() { tr '\n' ' ' <"$scratch/$1/ran"; }
stash_untouched() { [[ -z "$(demeter "$1" stash list)" && -z "$(demeter "$1" for-each-ref refs/stash)" ]]; }
parked() { demeter "$1" for-each-ref --format='%(refname)' refs/rdev-refresh/; }

updated() {
  local c="$1"
  [[ "$(demeter "$c" rev-parse HEAD)" == "$(origin_tip "$c")" &&
     "$(demeter "$c" symbolic-ref --short HEAD)" == main &&
     "$(ran "$c")" == "v2 " &&
     -z "$(problems "$c")" && -z "$(parked "$c")" ]] && stash_untouched "$c"
}

plant clean
run clean --refresh-run && updated clean && v=ok || v=bad
check "a clean checkout fast-forwards and runs the new postCreate" "$v"

plant other
echo mine >"$scratch/other/home/Demeter/g"
run other --refresh-run && updated other &&
  [[ "$(<"$scratch/other/home/Demeter/g")" == mine ]] && v=ok || v=bad
check "a local edit to a file origin did not change survives" "$v"

plant reapply
sed -i 's/^10$/ten-mine/' "$scratch/reapply/home/Demeter/f"
run reapply --refresh-run && updated reapply &&
  [[ "$(sed -n '1p;10p' "$scratch/reapply/home/Demeter/f" | tr '\n' ' ')" == "one-upstream ten-mine " ]] && v=ok || v=bad
check "a local edit to a file origin changed, in other lines, is re-applied on origin" "$v"

plant conflict
sed -i 's/^1$/one-mine/' "$scratch/conflict/home/Demeter/f"
run conflict --refresh-run
ref="$(parked conflict)"
[[ "$(demeter conflict rev-parse HEAD)" == "$(origin_tip conflict)" &&
   -z "$(demeter conflict status --porcelain)" &&
   "$(head -1 "$scratch/conflict/home/Demeter/f")" == one-upstream &&
   "$(ran conflict)" == "v2 " &&
   "$ref" == refs/rdev-refresh/local-* &&
   "$(demeter conflict show "$ref:f" | head -1)" == one-mine &&
   "$(problems conflict)" == *"$ref"*"stash apply $ref"* ]] && stash_untouched conflict && v=ok || v=bad
check "a conflicting local edit ends clean on origin, parked intact, with the restore command" "$v"
set_boot conflict boot-a 200
: >"$scratch/conflict/ran"
run conflict --refresh-run
[[ "$(problems conflict)" == *"stash apply $ref"* && "$(ran conflict)" == "v2 " ]] && v=ok || v=bad
check "the next refresh names the parked edit again" "$v"

plant noref
sed -i 's/^1$/one-mine/' "$scratch/noref/home/Demeter/f"
demeter noref update-ref refs/rdev-refresh HEAD
head="$(demeter noref rev-parse HEAD)"
run noref --refresh-run
[[ "$(demeter noref rev-parse HEAD)" == "$head" &&
   "$(head -1 "$scratch/noref/home/Demeter/f")" == one-mine &&
   "$(ran noref)" == "v1 " &&
   "$(problems noref)" == *"could not set the local edits aside"* ]] && stash_untouched noref && v=ok || v=bad
check "when the edits cannot be saved under a ref, nothing is reset and it is reported" "$v"

plant settings
link="$scratch/settings/home/.config/Code/User/settings.json"
mkdir -p "$(dirname "$link")"
ln -s "$scratch/settings/home/Demeter/vscode/settings.json" "$link"
sed -i --follow-symlinks 's/"Light"/"Dark"/' "$link"
run settings --refresh-run && updated settings &&
  [[ -L "$link" ]] &&
  grep -q '"editor.fontSize": 14' "$link" &&
  grep -q '"workbench.colorTheme": "Dark"' "$link" && v=ok || v=bad
check "a settings file edited through an outside symlink is updated and keeps the edit" "$v"

refused() {
  local c="$1" label="$2" want="$3" head="$4"
  [[ "$(demeter "$c" rev-parse HEAD)" == "$head" &&
     "$(<"$scratch/$c/home/Demeter/g")" == mine &&
     "$(ran "$c")" == "v1 " &&
     -z "$(parked "$c")" &&
     ! -e "$scratch/$c/home/Demeter/.git/rebase-merge" &&
     "$(problems "$c")" == *"$want"* ]] && stash_untouched "$c" && v=ok || v=bad
  check "$label" "$v"
}

plant untracked
echo upstream >"$scratch/untracked/seed/new"
seed_commit untracked add-new
echo mine >"$scratch/untracked/home/Demeter/new"
echo mine >"$scratch/untracked/home/Demeter/g"
head="$(demeter untracked rev-parse HEAD)"
run untracked --refresh-run
refused untracked "an untracked file at a path origin adds is not overwritten and is reported" "adds new" "$head"
[[ "$(<"$scratch/untracked/home/Demeter/new")" == mine ]] && v=ok || v=bad
check "the untracked file keeps its content" "$v"

plant blocked
mkdir -p "$scratch/blocked/seed/d"
echo upstream >"$scratch/blocked/seed/d/x"
seed_commit blocked add-dir
echo mine >"$scratch/blocked/home/Demeter/d"
echo mine >"$scratch/blocked/home/Demeter/g"
head="$(demeter blocked rev-parse HEAD)"
run blocked --refresh-run
refused blocked "any other refused fast-forward is reported, never silent" "refused to fast-forward" "$head"

plant rebase
echo local >"$scratch/rebase/home/Demeter/h"
demeter rebase add h
demeter rebase commit -qm local
echo mine >"$scratch/rebase/home/Demeter/g"
run rebase --refresh-run
[[ "$(demeter rebase rev-parse HEAD~1)" == "$(origin_tip rebase)" &&
   "$(demeter rebase symbolic-ref --short HEAD)" == main &&
   "$(<"$scratch/rebase/home/Demeter/h")" == local &&
   "$(<"$scratch/rebase/home/Demeter/g")" == mine &&
   "$(ran rebase)" == "v2 " && -z "$(problems rebase)" && -z "$(parked rebase)" ]] && stash_untouched rebase && v=ok || v=bad
check "local commits are rebased onto origin and a local edit survives" "$v"

plant diverge
sed -i 's/^1$/one-local/' "$scratch/diverge/home/Demeter/f"
demeter diverge commit -qam local
echo mine >"$scratch/diverge/home/Demeter/g"
head="$(demeter diverge rev-parse HEAD)"
run diverge --refresh-run
refused diverge "conflicting local commits abort the rebase, leave the checkout as it was and are reported" "conflict with origin/main" "$head"

plant topic
demeter topic switch -q -c topic
echo mine >"$scratch/topic/home/Demeter/g"
head="$(demeter topic rev-parse HEAD)"
run topic --refresh-run
refused topic "a checkout on another branch is not moved and is reported" "is on topic, not main" "$head"

plant detach
demeter detach switch -q --detach
echo mine >"$scratch/detach/home/Demeter/g"
head="$(demeter detach rev-parse HEAD)"
run detach --refresh-run
refused detach "a detached HEAD is not moved and is reported" "is on a detached HEAD" "$head"

plant unreachable
demeter unreachable remote set-url origin "$scratch/unreachable/missing.git"
echo mine >"$scratch/unreachable/home/Demeter/g"
head="$(demeter unreachable rev-parse HEAD)"
run unreachable --refresh-run
refused unreachable "an unreachable origin leaves the checkout and runs the installer" "git fetch failed" "$head"

plant nopost "postStart: true"
run nopost --refresh-run
[[ -z "$(ran nopost)" && "$(problems nopost)" == *"no postCreate"* ]] && v=ok || v=bad
check "an rdev.yaml with no postCreate is reported" "$v"

plant broken "postCreate: exit 3"
run broken --refresh-run
[[ "$(problems broken)" == *"installer failed (exit 1)"* ]] && v=ok || v=bad
check "a failing installer is reported with its exit status" "$v"

plant once
run once --refresh && run once --refresh && n1="$(ran once)"
set_boot once boot-a 200
run once --refresh && n2="$(ran once)"
set_boot once boot-b 200
run once --refresh && n3="$(ran once)"
[[ "$n1" == "v2 " && "$n2" == "v2 v2 " && "$n3" == "v2 v2 v2 " ]] && v=ok || v=bad
check "the refresh runs once per start key, again for a new start time or boot id" "$v"

plant killed 'postCreate: [ -e "$RAN.k" ] || { : >"$RAN.k"; kill -9 $(ps -o ppid= -p $PPID); }; echo v2 >>"$RAN"'
state="$scratch/killed/home/.rdev-bootstrap"
run killed --refresh || true
flock "$state/demeter.lock" true
k1="$( [[ -e "$state/refreshed" ]] && echo key || echo none )"
run killed --refresh
flock "$state/demeter.lock" true
[[ "$k1" == none && -e "$state/refreshed" && "$(ran killed)" == "v2 v2 " ]] && v=ok || v=bad
check "a killed run records no key, so the next trigger runs it again" "$v"

plant locked
state="$scratch/locked/home/.rdev-bootstrap"
mkdir -p "$state"
exec 8>"$state/demeter.lock"
flock -n 8
run locked --refresh
out="$(<"$scratch/locked/out")"
run locked --refresh-run
MIN_CPUS=100000 run locked || true
exec 8>&-
[[ "$out" == *"still running"* && -z "$(ran locked)" && ! -e "$state/refreshed" &&
   "$(<"$state/failed")" == Demeter ]] && v=ok || v=bad
check "while the lock is held nothing installs and the bootstrap records Demeter as failed" "$v"

plant first
MIN_CPUS=100000 run first || true
run first --refresh
[[ "$(ran first)" == "v1 " && -e "$scratch/first/home/.rdev-bootstrap/Demeter.done" ]] && v=ok || v=bad
check "a first bootstrap records the key, so the same start does not refresh" "$v"

grep -qx 'postStart: tools/rdev-bootstrap/bootstrap.sh --refresh' "$REPO_DIR/rdev.yaml" &&
  grep -q '^postCreate: .' "$REPO_DIR/rdev.yaml" && v=ok || v=bad
check "rdev.yaml runs the refresh on every start and keeps its postCreate" "$v"

hooked=0
while IFS= read -r name; do
  rc="$REPO_DIR/profiles/$name/.zshrc.local"
  [[ -f "$rc" && ! -L "$rc" ]] && grep -q 'tools/rdev-bootstrap/bootstrap.sh' "$rc" || continue
  hooked=$((hooked + 1))
  calls="$(grep -c -e '--refresh' "$rc" || true)"
  gated="$(grep -c -e 'Demeter\.done.*--refresh' "$rc" || true)"
  [[ $calls -gt 0 && $calls -eq $gated ]] && v=ok || v=bad
  check "profiles/$name/.zshrc.local calls --refresh only behind the Demeter.done gate" "$v"
done < <(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import profile_discovery; print("\n".join(profile_discovery.names()))' "$REPO_DIR/tests")
[[ $hooked -gt 0 ]] || check "a profile .zshrc.local runs the rdev bootstrap" bad

exit "$FAIL"
