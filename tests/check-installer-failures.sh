#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-installer-failures drives install.sh's failure recording under `set -e`
with stubs, and asserts:

  1. a failed mise install or upgrade is recorded with its retry command, and
     the run goes on to its later steps
  2. a failed extension update is recorded, and the next extension is still
     updated
  3. the end-of-run report passes with only listed lines, fails with any
     failure, and prints every failure
  4. main exits 1 only from the end-of-run report, after the drift check, the
     last step
  5. the terminal tools step cannot abort the run, and install-tools.sh exits
     1 when anything is still missing
  6. every retry command in the end block is shell-quoted, so a path with
     spaces runs as pasted
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-installer-failures.sh [rules]" >&2; exit 2 ;;
esac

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

printf '[tools]\nclaude-code = "latest"\nother = "latest"\n' >"$scratch/config.toml"

{
  cat <<'STUBS'
set -euo pipefail
mise() { [[ "$1" == ls ]]; }
info() { :; }
warn() { :; }
success() { echo "success:$*"; }
error() { echo "error:$*"; }
extension_version() { echo 1.0; }
install_extension() { [[ "$2" != broken.ext ]]; }
STALE_LEFT=()
INSTALL_FAILED=()
STUBS
  for fn in shell_command fail_step mise_config_tools install_mise_tools update_kept_extensions report_run; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
case "$2" in
  mise)
    install_mise_tools "$1"
    echo reached
    printf 'recorded:%s\n' "${INSTALL_FAILED[@]}"
    ;;
  ext)
    update_kept_extensions /bin/code broken.ext good.ext
    printf 'recorded:%s\n' "${INSTALL_FAILED[@]}"
    ;;
  quoted)
    bash -c "$(shell_command printf '%s|' -C "$1/tools/agent-watch" CODE="/Applications/Visual Studio Code.app/bin/code")"
    echo
    ;;
  listed)
    STALE_LEFT+=("claude-code has no mise copy, so other installs of it were not checked")
    if report_run; then echo report:0; else echo report:1; fi
    ;;
  failed)
    STALE_LEFT+=("listed line")
    fail_step "first failure"
    fail_step "second failure"
    if report_run; then echo report:0; else echo report:1; fi
    ;;
esac
DRIVE
} >"$scratch/drive.sh"

out="$(bash "$scratch/drive.sh" "$scratch/config.toml" mise)" || true
[[ "$out" == *$'\nreached\n'* &&
   "$out" == *"recorded:mise install failed. Retry with: mise install claude-code other"* &&
   "$out" == *"recorded:mise upgrade failed. Retry with: mise upgrade claude-code other"* ]] && v=ok || v=bad
check "a failed mise install and upgrade are recorded with their retry commands, and the run goes on" "$v"

out="$(bash "$scratch/drive.sh" - ext)" || true
[[ "$out" == *"recorded:Failed to update broken.ext. Retry with: code --install-extension broken.ext --force"* &&
   "$out" == *"success:good.ext already at 1.0"* ]] && v=ok || v=bad
check "a failed extension update is recorded and the next extension is still updated" "$v"

out="$(bash "$scratch/drive.sh" - listed)" || true
[[ "$out" == *"error:  claude-code has no mise copy"* && "$out" != *"error:Failed:"* && "$out" == *report:0 ]] && v=ok || v=bad
check "the report passes when it only lists what was not done" "$v"

out="$(bash "$scratch/drive.sh" - failed)" || true
[[ "$out" == *"error:  first failure"* && "$out" == *"error:  second failure"* &&
   "$out" == *"error:  listed line"* && "$out" == *report:1 ]] && v=ok || v=bad
check "the report fails and prints every failure when any step failed" "$v"

main_fn="$(sed -n '/^main() {$/,/^}$/p' "$REPO_DIR/install.sh")"
after_proceed="$(sed -n '/Proceed with this configuration/,$p' <<<"$main_fn")"
drift_line="$(grep -n '"$transform_check" check' <<<"$after_proceed" | head -n 1 | cut -d: -f1 || true)"
report_line="$(grep -n 'if ! report_run; then' <<<"$after_proceed" | cut -d: -f1 || true)"
exit_lines="$(grep -n 'exit 1' <<<"$after_proceed" | cut -d: -f1 | tr '\n' ' ' || true)"
[[ -n "$drift_line" && "$report_line" =~ ^[0-9]+$ && "$report_line" -gt "$drift_line" &&
   "$exit_lines" == "$((report_line + 3)) " ]] && v=ok || v=bad
check "main exits 1 only from the end-of-run report, after the drift check" "$v"

grep -qE '^ +"\$shell_dir/install-tools.sh" \|\|$' <<<"$main_fn" && v=ok || v=bad
tail_fn="$(sed -n '/Still missing: \$remaining/,/^else$/p' "$REPO_DIR/shell/install-tools.sh")"
[[ "$v" == ok && "$tail_fn" == *"exit 1"* ]] && v=ok || v=bad
check "the terminal tools step cannot abort the run, and install-tools.sh exits 1 when anything is missing" "$v"

out="$(bash "$scratch/drive.sh" "$scratch/dir with space" quoted)" || true
[[ "$out" == "-C|$scratch/dir with space/tools/agent-watch|CODE=/Applications/Visual Studio Code.app/bin/code|" ]] && v=ok || v=bad
unquoted="$(grep -E '(Retry with|Remove (it|them) with|still there after): [^$]*\$[^(]' "$REPO_DIR/install.sh" | grep -v ': \$command"' || true)"
[[ "$v" == ok && -z "$unquoted" ]] && v=ok || v=bad
check "every retry command is shell-quoted, so a path with spaces runs as pasted" "$v"

exit "$FAIL"
