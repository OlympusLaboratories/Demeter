#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-installer-mise drives the mise step of install.sh under `set -e` with a
stubbed mise and brew, and asserts:

  1. the step succeeds when claude-code is not the last tool in the config, so
     the installer goes on to its later steps
  2. the cask removal is still offered for claude-code
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-installer-mise.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

printf '[tools]\nclaude-code = "latest"\nother = "latest"\n' >"$scratch/config.toml"

{
  cat <<'STUBS'
set -euo pipefail
mise() { return 0; }
brew() { return 0; }
info() { :; }
warn() { :; }
ask() { echo "asked:$1"; return 1; }
STUBS
  for fn in mise_config_tools offer_cask_removal install_mise_tools; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
if true; then
  install_mise_tools "$1"
fi
echo reached
DRIVE
} >"$scratch/drive.sh"

out="$(bash "$scratch/drive.sh" "$scratch/config.toml")" || true

FAIL=0
for want in reached "asked:  Uninstall the claude-code cask?"; do
  if grep -qxF "$want" <<<"$out"; then
    echo "  ok   — $want"
  else
    echo "  FAIL — missing '$want'"
    FAIL=1
  fi
done

exit "$FAIL"
