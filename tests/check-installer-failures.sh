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
  5. the terminal tools step cannot abort the run, and install-tools.sh can
     exit 1 for what is still missing; check-install-tools.sh drives when
  6. every retry command in the end block is shell-quoted, so a path with
     spaces runs as pasted
  7. the stale-install step is reached only through run_contained, in plain
     statements; an unset variable, a failed command, an exit of any status
     or a failing mktemp inside a contained step is one failed step, the
     later steps run and the run exits 1, under every bash found; failures
     recorded inside come back, and a clean step exits 0
  8. a failed run with no terminal pushes its failure list through notify.py
     once per changed list, tries again after a failed push, is bounded by
     NOTIFY_TIMEOUT, never pushes on the Pi and strips the session ids; a
     clean run clears the record; every shipped notify.py accepts the
     arguments the installer passes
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
check "the terminal tools step cannot abort the run, and install-tools.sh can exit 1 for what is still missing" "$v"

out="$(bash "$scratch/drive.sh" "$scratch/dir with space" quoted)" || true
[[ "$out" == "-C|$scratch/dir with space/tools/agent-watch|CODE=/Applications/Visual Studio Code.app/bin/code|" ]] && v=ok || v=bad
unquoted="$(grep -E '(Retry with|Remove (it|them) with|still there after): [^$]*\$[^(]' "$REPO_DIR/install.sh" | grep -v ': \$command"' || true)"
[[ "$v" == ok && -z "$unquoted" ]] && v=ok || v=bad
check "every retry command is shell-quoted, so a path with spaces runs as pasted" "$v"

calls="$(grep -nE '(check_stale_installs|remove_stale_copies)' "$REPO_DIR/install.sh" |
  grep -vE '^[0-9]+:(check_stale_installs|remove_stale_copies)\(\) \{$' || true)"
plain="$(grep -cE '^[0-9]+:[[:space:]]*run_contained "[^"]*" "[^"]*" (check_stale_installs|remove_stale_copies) ' <<<"$calls" || true)"
[[ "$calls" == *check_stale_installs* && "$calls" == *remove_stale_copies* &&
   "$plain" -eq "$(grep -c . <<<"$calls")" && "$calls" != *"||"* && "$calls" != *"&&"* ]] && v=ok || v=bad
check "the stale-install step is reached only through run_contained, in plain statements" "$v"

{
  cat <<'STUBS'
set -euo pipefail
error() { echo "error:$*"; }
STALE_LEFT=()
INSTALL_FAILED=()
STUBS
  for fn in fail_step run_contained_save run_contained report_run; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
step_unset() { echo before; printf '%s\n' "$never_set"; echo after; }
step_false() { false; echo after; }
step_exit3() { exit 3; }
step_exit0() { exit 0; }
step_recorded() { fail_step "recorded failure"; STALE_LEFT+=("listed line"); }
step_clean() { :; }
run_contained "the stub step" retry-here "step_$1"
echo later:ran
if ! report_run; then
  exit 1
fi
echo clean
DRIVE
} >"$scratch/contain.sh"
mkdir -p "$scratch/nomktemp"
printf '#!/bin/sh\nexit 1\n' >"$scratch/nomktemp/mktemp"
chmod +x "$scratch/nomktemp/mktemp"

shells=("$BASH")
[[ /bin/bash -ef "$BASH" ]] || shells+=(/bin/bash)
for shell in "${shells[@]}"; do
  version="$("$shell" -c 'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"')"
  v=ok
  for step in unset false exit3 exit0; do
    status=0
    out="$("$shell" "$scratch/contain.sh" "$step" 2>&1)" || status=$?
    [[ "$status" -eq 1 && "$out" == *later:ran* &&
       "$out" == *"error:  Checking the stub step stopped before it finished (exit "*"). Retry with: retry-here"* ]] || v=bad
  done
  status=0
  out="$("$shell" "$scratch/contain.sh" exit3 2>&1)" || status=$?
  [[ "$out" == *"(exit 3)"* ]] || v=bad
  check "bash $version: an unset variable, a failed command and an exit 3 or exit 0 are one failed step, the later step runs, exit 1" "$v"

  status=0
  out="$("$shell" "$scratch/contain.sh" recorded 2>&1)" || status=$?
  [[ "$status" -eq 1 && "$out" == *later:ran* && "$out" == *"error:  recorded failure"* &&
     "$out" == *"error:  listed line"* && "$out" != *"stopped before"* ]] && v=ok || v=bad
  status=0
  out="$("$shell" "$scratch/contain.sh" clean 2>&1)" || status=$?
  [[ "$v" == ok && "$status" -eq 0 && "$out" == *clean && "$out" != *error:* ]] && v=ok || v=bad
  check "bash $version: failures recorded inside come back to the report, and a clean step exits 0" "$v"

  status=0
  out="$(PATH="$scratch/nomktemp:$PATH" "$shell" "$scratch/contain.sh" clean 2>&1)" || status=$?
  [[ "$status" -eq 1 && "$out" == *later:ran* &&
     "$out" == *"error:  Checking the stub step could not start, because mktemp failed. Retry with: retry-here"* ]] && v=ok || v=bad
  check "bash $version: a failing mktemp is a failed step, the later step runs, exit 1" "$v"
done

{
  cat <<'STUBS'
set -euo pipefail
error() { :; }
STUBS
  sed -n '/^SKIP_LIST=($/,/^)$/p' "$REPO_DIR/install.sh"
  for fn in should_skip run_with_timeout record_run_result; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
machine="$1"
shift
INSTALL_FAILED=("$@")
record_run_result "$machine"
echo recorded
DRIVE
} >"$scratch/record.sh"

push_home="$scratch/push-home"
state="$push_home/.local/state/demeter"
mkdir -p "$push_home/.claude/hooks"
cat >"$push_home/.claude/hooks/notify.py" <<'PY'
import os
import sys
import time
with open(os.environ["STUB_LOG"], "a") as log:
    log.write("%s|%s|%s|%s\n" % (" ".join(sys.argv[1:]), os.environ.get("CLAUDE_CODE_SESSION_ID", "-"),
                                 os.environ.get("CLAUDE_SESSION_ID", "-"), sys.stdin.read().strip().replace("\n", ";")))
if os.environ.get("STUB_NOTIFY_HANG"):
    time.sleep(30)
sys.exit(int(os.environ.get("STUB_NOTIFY_EXIT", "0")))
PY
record() {
  (cd "$scratch" && env -u XDG_STATE_HOME HOME="$push_home" STUB_LOG="$scratch/push.log" "$BASH" "$scratch/record.sh" "$@")
}
pushes() { grep -c . "$scratch/push.log" 2>/dev/null || true; }

out="$(record mac "first failure")"
[[ "$out" == recorded && "$(pushes)" -eq 1 && "$(cat "$state/install-failed")" == "first failure" &&
   "$(cat "$state/install-failed.notified")" == "first failure" ]] && v=ok || v=bad
record mac "first failure" >/dev/null
[[ "$v" == ok && "$(pushes)" -eq 1 ]] && v=ok || v=bad
check "a failed run pushes its failure list once and records it, and the same list is not pushed again" "$v"

STUB_NOTIFY_EXIT=1 record mac "second failure" >/dev/null
[[ "$(pushes)" -eq 2 && "$(cat "$state/install-failed.notified")" == "first failure" ]] && v=ok || v=bad
record mac "second failure" >/dev/null
[[ "$v" == ok && "$(pushes)" -eq 3 && "$(cat "$state/install-failed.notified")" == "second failure" ]] && v=ok || v=bad
check "a push that fails is tried again on the next failed run" "$v"

started="$SECONDS"
out="$(NOTIFY_TIMEOUT=2 STUB_NOTIFY_HANG=1 record mac "third failure")"
took=$((SECONDS - started))
[[ "$out" == recorded && "$took" -lt 15 && "$(cat "$state/install-failed.notified")" == "second failure" ]] && v=ok || v=bad
check "a push that hangs ends at NOTIFY_TIMEOUT (${took}s) and the run goes on" "$v"

before="$(pushes)"
record pi "pi failure" >/dev/null
[[ "$(pushes)" -eq "$before" && "$(cat "$state/install-failed")" == "pi failure" ]] && v=ok || v=bad
check "the Pi records its failure list and never pushes" "$v"

CLAUDE_CODE_SESSION_ID=session-one CLAUDE_SESSION_ID=session-two record mac "fourth failure" "fifth failure" >/dev/null
last="$(tail -n 1 "$scratch/push.log")"
[[ "$last" == "--ping --level failure --title Demeter install failed on "*"|-|-|fourth failure;fifth failure" ]] && v=ok || v=bad
check "the push strips the session ids and sends every failure as the body" "$v"

record mac >/dev/null
[[ ! -e "$state/install-failed" && ! -e "$state/install-failed.notified" ]] && v=ok || v=bad
check "a clean run clears the failure record" "$v"

v=ok
found=0
while IFS= read -r profile; do
  found=$((found + 1))
  real_home="$scratch/real-$profile"
  mkdir -p "$real_home/.claude/hooks"
  ln -s "$REPO_DIR/profiles/$profile/.claude/hooks/notify.py" "$real_home/.claude/hooks/notify.py"
  (cd "$scratch" && env -u XDG_STATE_HOME -u CLAUDE_PROJECTS HOME="$real_home" "$BASH" "$scratch/record.sh" mac "real failure") >/dev/null 2>&1 || true
  grep -q -- "--ping failure failed: sender missing" "$real_home/.claude/notify-state/notify.log" 2>/dev/null || {
    echo "  $profile: notify.py did not reach its sender with the installer's arguments"
    v=bad
  }
done < <(python3 "$REPO_DIR/tests/profile_discovery.py" discover hooks)
[[ "$found" -gt 0 ]] || v=bad
check "every shipped notify.py ($found) accepts the installer's --ping arguments" "$v"

exit "$FAIL"
