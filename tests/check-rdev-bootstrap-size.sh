#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPT="$REPO_DIR/tools/rdev-bootstrap/bootstrap.sh"

rules() {
  cat <<'RULES'
check-rdev-bootstrap-size runs tools/rdev-bootstrap/bootstrap.sh under a
scratch HOME, with stub git, nproc and timeout and a planted meminfo and
cgroup memory.max, so it reaches no network and no real HOME, and asserts:

  1. an instance under the CPU floor, under the memory floor, or with a cgroup
     memory limit under the floor while MemTotal clears it, clones only
     Demeter, names the skipped repos in the log, writes no done marker and
     records no failure
  2. an instance exactly at both floors clones every repo in REPOS and writes
     the done marker, whether the memory comes from the cgroup limit or from
     MemTotal alone
  3. a run on a big enough instance after a small one clones every repo the
     small one skipped, so a resize needs nothing done by hand
  4. REPOS parses to more than one repo, so no case passes vacuously

Off Linux it prints a skip, asserts nothing and exits 0, because the bootstrap
runs only on the Linux rdev box and calls flock.
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-rdev-bootstrap-size.sh [rules]" >&2; exit 2 ;;
esac

if [[ "$(uname -s)" != Linux ]]; then
  echo "  skip — the rdev bootstrap runs only on Linux"
  exit 0
fi

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

FAIL=0
check() {
  if [[ "$2" == ok ]]; then
    echo "  ok   — $1"
  else
    echo "  FAIL — $1"
    FAIL=1
  fi
}

repos=()
while IFS= read -r name; do
  repos+=("$name")
done < <(sed -n '/^REPOS=($/,/^)$/s/^ *"\([^|]*\)|.*/\1/p' "$SCRIPT")
[[ ${#repos[@]} -gt 1 && "${repos[0]}" == Demeter ]] && v=ok || v=bad
check "REPOS parses to ${#repos[@]} repos, Demeter first" "$v"
all="$(printf '%s\n' "${repos[@]}" | sort)"
others="$(printf '%s\n' "${repos[@]:1}" | sort)"

mkdir -p "$scratch/bin"
printf '#!/usr/bin/env bash\nbasename "$4" >>"$CLONES"\nmkdir -p "$4/.git"\n' >"$scratch/bin/git"
printf '#!/usr/bin/env bash\necho "$FAKE_CPUS"\n' >"$scratch/bin/nproc"
printf '#!/usr/bin/env bash\nshift\nexec "$@"\n' >"$scratch/bin/timeout"
chmod +x "$scratch/bin/git" "$scratch/bin/nproc" "$scratch/bin/timeout"

GIB_KIB=1048576
GIB=1073741824

run() {
  local home="$1" cpus="$2" memtotal_kib="$3" limit="$4"
  mkdir -p "$home"
  printf 'MemTotal:       %s kB\n' "$memtotal_kib" >"$scratch/meminfo"
  printf '%s\n' "$limit" >"$scratch/memory.max"
  : >"$scratch/clones"
  env -u RDEV_BOOTSTRAP_MIN_CPUS -u RDEV_BOOTSTRAP_MIN_MEM_GIB \
    HOME="$home" PATH="$scratch/bin:$PATH" FAKE_CPUS="$cpus" CLONES="$scratch/clones" \
    RDEV_BOOTSTRAP_MEMINFO="$scratch/meminfo" RDEV_BOOTSTRAP_CGROUP_MEM="$scratch/memory.max" \
    "$SCRIPT" >"$scratch/log" 2>&1
}

small() {
  local label="$1" home="$scratch/$2"
  shift 2
  run "$home" "$@" && status=0 || status=$?
  [[ $status -eq 0 &&
     "$(sort "$scratch/clones")" == Demeter &&
     ! -e "$home/.rdev-bootstrap/done" &&
     ! -s "$home/.rdev-bootstrap/failed" &&
     "$(<"$scratch/log")" == *"skipped ${repos[*]:1}"* ]] && v=ok || v=bad
  check "$label clones only Demeter, logs the skip, writes no done marker and no failure" "$v"
}

big() {
  local label="$1" home="$scratch/$2" want="$3"
  shift 3
  run "$home" "$@" && status=0 || status=$?
  [[ $status -eq 0 &&
     "$(sort "$scratch/clones")" == "$want" &&
     -e "$home/.rdev-bootstrap/done" &&
     ! -s "$home/.rdev-bootstrap/failed" ]] && v=ok || v=bad
  check "$label" "$v"
}

small "cpu-xs (2 CPUs, 2.2 GiB cgroup limit)" xs 2 $((8 * GIB_KIB)) $((22 * GIB / 10))
small "4 CPUs with a 2.2 GiB cgroup limit under 8 GiB MemTotal" hicpu 4 $((8 * GIB_KIB)) $((22 * GIB / 10))
small "2 CPUs with ample memory" cpus 2 $((32 * GIB_KIB)) max
small "4 CPUs with a cgroup limit 1 KiB under 4 GiB" under 4 $((32 * GIB_KIB)) $((4 * GIB - 1024))
big "exactly 4 CPUs and a 4 GiB cgroup limit clones every repo and writes done" at-limit "$all" 4 $((32 * GIB_KIB)) $((4 * GIB))
big "exactly 4 CPUs and 4 GiB MemTotal with no cgroup limit clones every repo" at-total "$all" 4 $((4 * GIB_KIB)) max
big "a resize after a cpu-xs run clones every skipped repo and writes done" xs "$others" 8 $((32 * GIB_KIB)) $((24 * GIB))

exit "$FAIL"
