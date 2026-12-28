#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-tracked-ignored fails when git tracks a file that .gitignore names.

  an ignore rule stops a plain `git add` and nothing else. a file added with
  `git add -f`, or added before its rule existed, stays tracked, and every
  later edit to it is committed.

  only .gitignore files are read. the machine-wide ignore file and
  .git/info/exclude are not, so the result is the same on every machine and in
  CI.

  exit 0 when no tracked file is ignored, 1 with each path otherwise.
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-tracked-ignored.sh [rules]" >&2; exit 2 ;;
esac

tracked="$(git -C "$REPO_DIR" ls-files -ci --exclude-per-directory=.gitignore)"

if [[ -n "$tracked" ]]; then
  echo "tracked, but named by .gitignore:" >&2
  echo "$tracked" >&2
  exit 1
fi

echo "ok: no tracked file is named by .gitignore"
