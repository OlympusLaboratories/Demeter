#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-installer-mise drives the mise step of install.sh under `set -e` with a
stubbed mise, and asserts:

  1. the step succeeds when claude-code is not the last tool in the config, so
     the installer goes on to its later steps
  2. every tool in the config is installed and upgraded
  3. every npm: tool in mise/global.toml has node declared in the same file,
     because mise needs npm to install the tool and node to run it, and a
     machine whose own mise config or Homebrew supplies node hides the gap;
     a file that parses to no tools fails rather than passing vacuously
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
mise() { echo "mise:$*"; }
info() { :; }
warn() { :; }
STUBS
  for fn in mise_config_tools install_mise_tools; do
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
for want in reached "mise:install claude-code other" "mise:upgrade claude-code other"; do
  if grep -qxF "$want" <<<"$out"; then
    echo "  ok   — $want"
  else
    echo "  FAIL — missing '$want'"
    FAIL=1
  fi
done

{
  sed -n '/^mise_config_tools() {$/,/^}$/p' "$REPO_DIR/install.sh"
  cat <<'PARSE'
mise_config_tools "$1"
PARSE
} >"$scratch/parse.sh"
real="$(bash "$scratch/parse.sh" "$REPO_DIR/mise/global.toml")"

if [[ -z "$real" ]]; then
  echo "  FAIL — no tools parsed from mise/global.toml"
  FAIL=1
elif grep -q '^npm:' <<<"$real" && ! grep -qx node <<<"$real"; then
  echo "  FAIL — mise/global.toml declares $(grep '^npm:' <<<"$real" | paste -sd ' ' -) without node"
  FAIL=1
else
  echo "  ok   — every npm: tool in mise/global.toml has node beside it"
fi

exit "$FAIL"
