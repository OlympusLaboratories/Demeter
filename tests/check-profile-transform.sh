#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-profile-transform runs profiles/check-transform.py check, so the profile
drift check is part of the suite tests/run-all.sh runs.

  it is a tests/ file so run-all.sh discovers it with no hand-written entry.
  profiles/check-transform.py is not a tests/ file, so before this the suite
  never ran it. autopilot's base check runs the repository's own test command
  on the merged tree, and on one run it took an agent to remember the drift
  check at the merge gate. this file is what makes the suite remember it.

  .github/workflows/check-transform.yml stays a separate workflow and still
  runs the same check on any pull request touching profiles/. the overlap is
  one run of well under a second, deliberately accepted.

  the exit status is check-transform.py's own: 0 for no drift outside the
  allowlist, non-zero for drift.
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-profile-transform.sh [rules]" >&2; exit 2 ;;
esac

exec python3 "$REPO_DIR/profiles/check-transform.py" check
