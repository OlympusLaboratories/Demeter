#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-installer-profiles drives install.sh's profile list over a planted
profiles folder that also holds a __pycache__, which Python creates there when
a test imports check-transform.py, and asserts:

  1. the help text lists every real profile and not __pycache__
  2. the menu offers only the real profiles, and Enter picks the first of them
  3. one real profile beside __pycache__ is selected without a question
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-installer-profiles.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/two/alpha" "$scratch/two/beta" "$scratch/two/__pycache__" \
  "$scratch/one/alpha" "$scratch/one/__pycache__"

{
  cat <<'STUBS'
set -euo pipefail
error() { echo "error:$*"; }
bold() { :; }
BOLD="" RESET="" ASSUME_YES=false
PROFILES_DIR="$1"
STUBS
  for fn in usage resolve_profile; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
"$2"
DRIVE
} >"$scratch/drive.sh"

FAIL=0
report() {
  if [[ "$2" == "$3" ]]; then
    echo "  ok   — $1"
  else
    printf '  FAIL — %s\n         want: %s\n         got:  %s\n' "$1" "$2" "$3"
    FAIL=1
  fi
}

out="$(bash "$scratch/drive.sh" "$scratch/two" usage | sed -n 's/^  - //p' | paste -sd ' ' -)" || true
report "the help text lists every real profile and not __pycache__" "alpha beta" "$out"

out="$(bash "$scratch/drive.sh" "$scratch/two" resolve_profile 2>"$scratch/menu" <<<"")" || true
report "the menu offers only the real profiles" "1) alpha 2) beta" \
  "$(sed -n 's/^  \([0-9]*) \)/\1/p' "$scratch/menu" | paste -sd ' ' -)"
report "Enter at the menu picks the first real profile" "$scratch/two/alpha" "$out"

out="$(bash "$scratch/drive.sh" "$scratch/one" resolve_profile 2>&1 </dev/null)" || true
report "one real profile beside __pycache__ is selected without a question" "$scratch/one/alpha" "$out"

exit "$FAIL"
