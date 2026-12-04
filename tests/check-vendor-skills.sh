#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIL=0

ok()  { echo "  ok   — $*"; }
bad() { echo "  FAIL — $*"; FAIL=$((FAIL + 1)); }

check() {
  local label="$1" want="$2" got="$3"
  if [[ "$want" == "$got" ]]; then
    ok "$label"
  else
    bad "$label: want '$want', got '$got'"
  fi
}

rules() {
  cat <<'RULES'
check-vendor-skills drives lib/vendor.sh against planted repositories, with no
network, and asserts:

  1. a first sync fetches the listed paths
  2. a second sync with no upstream change reports the same revision
  3. an upstream commit is picked up by the next sync
  4. an unreachable upstream fails the sync and keeps the fetched copy
  5. an upstream that drops a listed path fails the sync and keeps the copy
  6. a vendor skill that shares a name with a profile skill is never planned
     as ready
  7. every row of the real _vendor/skills.txt has a distinct skill name
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-vendor-skills.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
export GIT_CONFIG_GLOBAL="$scratch/gitconfig" GIT_CONFIG_SYSTEM=/dev/null
git config --global user.email test@example.invalid
git config --global user.name test
git config --global commit.gpgsign false
git config --global init.defaultBranch main

# shellcheck source-path=SCRIPTDIR
# shellcheck source=../lib/vendor.sh
source "$REPO_DIR/lib/vendor.sh"

origin="$scratch/up/skills"
mkdir -p "$origin"
git -C "$origin" init -q
git -C "$origin" config uploadpack.allowFilter true

publish() {
  mkdir -p "$origin/skills/$1"
  echo "$2" >"$origin/skills/$1/SKILL.md"
  git -C "$origin" add -A
  git -C "$origin" commit -qm "$2"
}

publish alpha one
publish beta one

url="file://$origin"
manifest="$scratch/skills.txt"
cache="$scratch/cache"
profile="$scratch/profile"
printf '# comment\nalpha %s skills/alpha\nbeta %s skills/beta\n' "$url" "$url" >"$manifest"
mkdir -p "$profile/beta"
echo mine >"$profile/beta/SKILL.md"
copy="$(vendor_repo_dir "$cache" "$url")/skills/alpha/SKILL.md"

sync() { vendor_sync_repo "$manifest" "$cache" "$url"; }

first="$(sync)" || first=failed
check "first sync fetches" one "$(cat "$copy" 2>/dev/null)"

second="$(sync)" || second=failed
check "unchanged upstream keeps the revision" "${first#- } ${first#- }" "$second"

publish alpha two
sync >/dev/null || true
check "upstream commit is picked up" two "$(cat "$copy")"

mv "$origin" "$origin.gone"
status=0
sync >/dev/null || status=$?
check "unreachable upstream fails" 1 "$status"
check "unreachable upstream keeps the copy" two "$(cat "$copy")"
mv "$origin.gone" "$origin"

git -C "$origin" rm -rq skills/alpha
git -C "$origin" commit -qm drop
status=0
sync >/dev/null || status=$?
check "dropped path fails" 1 "$status"
check "dropped path keeps the copy" two "$(cat "$copy")"

plan="$(vendor_plan "$manifest" "$cache" "$profile")"
check "fetched skill is ready" ready "$(awk '$1 == "alpha" { print $2 }' <<<"$plan")"
check "profile skill wins a name collision" collides "$(awk '$1 == "beta" { print $2 }' <<<"$plan")"

check "real manifest names are distinct" "" \
  "$(vendor_rows "$REPO_DIR/_vendor/skills.txt" | awk '{ print $1 }' | sort | uniq -d)"

[[ "$FAIL" -eq 0 ]]
