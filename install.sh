#!/usr/bin/env bash
# Demeter dotfile installer
# Symlinks files from a profile directory (profiles/<name>/) to the appropriate locations.
# Supports per-machine file selection via a skip list.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROFILES_DIR="$REPO_DIR/profiles"
ASSUME_YES=false
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

# shellcheck source-path=SCRIPTDIR
# shellcheck source=vscode/lib.sh
source "$REPO_DIR/vscode/lib.sh"
# shellcheck source=lib/paths.sh
source "$REPO_DIR/lib/paths.sh"
# shellcheck source=lib/vendor.sh
source "$REPO_DIR/lib/vendor.sh"
# shellcheck source=lib/stale.sh
source "$REPO_DIR/lib/stale.sh"

STALE_LEFT=()
INSTALL_FAILED=()

# ── helpers ───────────────────────────────────────────────────────────────────

info()    { echo -e "${CYAN}${*}${RESET}"; }
success() { echo -e "${GREEN}✓ ${*}${RESET}"; }
warn()    { echo -e "${YELLOW}! ${*}${RESET}"; }
error()   { echo -e "${RED}✗ ${*}${RESET}"; }
bold()    { echo -e "${BOLD}${*}${RESET}"; }

shell_command() {
  local quoted
  printf -v quoted '%q ' "$@"
  echo "${quoted% }"
}

fail_step() {
  error "$1"
  INSTALL_FAILED+=("$1")
  return 0
}

run_contained_save() {
  local record="$1" failed="$2" left="$3" entry
  for entry in ${INSTALL_FAILED[@]+"${INSTALL_FAILED[@]:$failed}"}; do
    printf 'F%s\n' "$entry"
  done >>"$record"
  for entry in ${STALE_LEFT[@]+"${STALE_LEFT[@]:$left}"}; do
    printf 'L%s\n' "$entry"
  done >>"$record"
}

run_contained() {
  local what="$1" command="$2" fn="$3" record status line finished=""
  shift 3
  if ! record="$(mktemp 2>/dev/null)"; then
    fail_step "Checking $what could not start, because mktemp failed. Retry with: $command"
    return 0
  fi
  local failed="${#INSTALL_FAILED[@]}" left="${#STALE_LEFT[@]}"
  set +e
  (
    set -euo pipefail
    # shellcheck disable=SC2064
    trap "run_contained_save $(printf '%q' "$record") $failed $left" EXIT
    "$fn" "$@"
    printf 'D\n' >>"$record"
  )
  status=$?
  set -e
  if [[ -r "$record" ]]; then
    while IFS= read -r line; do
      case "$line" in
        F*) INSTALL_FAILED+=("${line#F}") ;;
        L*) STALE_LEFT+=("${line#L}") ;;
        D) finished=1 ;;
      esac
    done <"$record"
  fi
  rm -f "$record"
  if [[ "$status" -ne 0 || -z "$finished" ]]; then
    fail_step "Checking $what stopped before it finished (exit $status). Retry with: $command"
  fi
  return 0
}

ask() {
  local prompt="$1" default="${2:-y}"
  local yn_display
  [[ "$default" == "y" ]] && yn_display="[Y/n]" || yn_display="[y/N]"
  echo -en "${BOLD}${prompt} ${yn_display} ${RESET}"
  if [[ "$ASSUME_YES" == true ]]; then
    echo "y"
    return 0
  fi
  read -r reply
  reply="${reply:-$default}"
  [[ "$reply" =~ ^[Yy]$ ]]
}

enter_repo() {
  local name
  for name in DEMETER_ZSH_PLUGINS PEACOCK_SCAN_ROOT; do
    [[ -z "${!name:-}" || "${!name}" == /* ]] || export "$name=$PWD/${!name}"
  done
  cd "$REPO_DIR"
}

prevent_tool_prompts() {
  local checkout
  checkout="$(cd "$REPO_DIR" && pwd -P)"
  MISE_CEILING_PATHS="$(dirname "$checkout")"
  export MISE_CEILING_PATHS MISE_TRUSTED_CONFIG_PATHS="$checkout" GIT_TERMINAL_PROMPT=0
  [[ "$ASSUME_YES" == true ]] || return 0
  GIT_ASKPASS="$(type -P false)"
  export GIT_ASKPASS SUDO_ASKPASS="$GIT_ASKPASS" DEMETER_ASSUME_YES=true
  exec </dev/null
}

# ── profile selection & machine ───────────────────────────────────────────────

# Usage / help text. Enumerates the available profiles under profiles/.
usage() {
  cat <<EOF
Usage: ${0##*/} [-y|--yes] [profile]

  -y, --yes Answer yes to every prompt instead of reading stdin. Needs an
            explicit profile when more than one exists, since there is no
            safe default for which machine you are. A tool that needs a
            password fails at once instead of waiting.
  profile   Profile to install. Either the name of a directory under
            profiles/ (e.g. larrabeedylan_work_linux) or a path to a
            profile directory. If omitted, auto-selects when only one
            profile exists, otherwise prompts interactively.

Available profiles:
EOF
  local listed=0
  for dir in "$PROFILES_DIR"/*/; do
    [[ -d "$dir" && "$dir" != */__pycache__/ ]] || continue
    echo "  - $(basename "$dir")"
    listed=1
  done
  [[ "$listed" -eq 0 ]] && echo "  (none found in $PROFILES_DIR)"
}

# Resolve the profile directory to install.
#   - With an argument: accept a bare profile name (under profiles/) or a path.
#   - Without one: auto-select if a single profile exists, else prompt.
# Prints the absolute profile directory to stdout; all prompts go to stderr so
# they don't pollute the captured value.
resolve_profile() {
  local arg="${1:-}"

  if [[ -n "$arg" ]]; then
    local candidate=""
    if [[ -d "$arg" ]]; then
      candidate="$arg"                    # explicit path to a profile dir
    elif [[ -d "$PROFILES_DIR/$arg" ]]; then
      candidate="$PROFILES_DIR/$arg"      # bare name under profiles/
    else
      error "Profile not found: $arg" >&2
      usage >&2
      exit 1
    fi
    ( cd "$candidate" && pwd )            # normalize to absolute, no trailing slash
    return
  fi

  local candidates=()
  for dir in "$PROFILES_DIR"/*/; do
    [[ -d "$dir" && "$dir" != */__pycache__/ ]] || continue
    candidates+=("$(basename "$dir")")
  done

  if [[ ${#candidates[@]} -eq 0 ]]; then
    error "No profiles found in $PROFILES_DIR." >&2
    exit 1
  elif [[ ${#candidates[@]} -eq 1 ]]; then
    echo "$PROFILES_DIR/${candidates[0]}"
  else
    bold "\nAvailable profiles:" >&2
    local i=1
    for c in "${candidates[@]}"; do
      echo "  $i) $c" >&2
      ((i++))
    done
    if [[ "$ASSUME_YES" == true ]]; then
      error "--yes needs an explicit profile: ${#candidates[@]} exist and none is a safe default." >&2
      usage >&2
      exit 1
    fi
    echo -en "${BOLD}Select your profile (default: 1): ${RESET}" >&2
    read -r choice
    choice="${choice:-1}"
    if ! [[ "$choice" =~ ^[0-9]+$ ]] || (( choice < 1 || choice > ${#candidates[@]} )); then
      error "Invalid selection: $choice" >&2
      exit 1
    fi
    echo "$PROFILES_DIR/${candidates[$((choice-1))]}"
  fi
}

detect_machine() {
  # Heuristic: macOS = local machine, Raspberry Pi = headless app host,
  # other Linux = remote dev box. The Pi runs no editor and its Claude Code
  # config is owned by another repo, so it cannot share "linux" with rdev.
  local os
  os="$(uname -s)"
  if [[ "$os" == "Darwin" ]]; then
    echo "mac"
  elif [[ -f /etc/rpi-issue ]]; then
    echo "pi"
  else
    echo "linux"
  fi
}

# ── skip list ─────────────────────────────────────────────────────────────────
# Files/dirs to skip on specific machines.
# Format: "filename:machine"  (machine = mac | linux | pi | both)
# "both" means skip everywhere. Add more entries as needed.

SKIP_LIST=(
  # ".bash_profile:linux"   # example: skip bash_profile on linux

  # The Pi is a headless app host with no editor and no interactive shell for
  # the service user the profile installs as. settings.json and CLAUDE.md are
  # owned by the Gaia repo there and must not be linked over; see
  # profiles/larrabeedylan_home_pi/AGENTS.md.
  "vscode:pi"
  "shell:pi"
  "tools:pi"
  "settings.json:pi"
  "CLAUDE.md:pi"
  "stale-installs:pi"
  "failure-ping:pi"
  "gh-auth:mac"
  "gh-auth:pi"
  "git-credential:pi"
)

should_skip() {
  local file="$1" machine="$2"
  for entry in "${SKIP_LIST[@]+"${SKIP_LIST[@]}"}"; do
    local f="${entry%%:*}" m="${entry##*:}"
    if [[ "$f" == "$file" && ( "$m" == "$machine" || "$m" == "both" ) ]]; then
      return 0
    fi
  done
  return 1
}

is_rdev_managed() {
  local rel="$1" manifest="$HOME/.rdev-managed.json" managed
  [[ -f "$manifest" ]] || return 1
  while IFS= read -r managed; do
    [[ "$managed" == "$rel" ]] && return 0
  done < <(sed -n 's/^[[:space:]]*"\([^"]*\)"[[:space:]]*:.*/\1/p' "$manifest")
  return 1
}

# ── git ───────────────────────────────────────────────────────────────────────

git_ignores_probe() {
  local pattern="$1" probe status=1
  probe="$(mktemp -d)"
  if git -C "$probe" init -q >/dev/null 2>&1 &&
     git -C "$probe" check-ignore -q "$pattern" >/dev/null 2>&1; then
    status=0
  fi
  rm -rf "$probe"
  return "$status"
}

# Fields a notification config still needs before the hook can send anything.
# A placeholder is only half of it: a "<key>_file" form points at a credential
# file the machine is expected to already have, and that file can be absent or
# blank — which a REPLACE_ME grep cannot see, so a config using it reported as
# configured and the hook then failed silently on every send.
notify_unresolved() {
  local config="$1"
  [[ -f "$config" ]] || return 0
  command -v python3 >/dev/null 2>&1 || { grep -n 'REPLACE_ME' "$config" || true; return 0; }
  python3 - "$config" <<'NOTIFYPY'
import json
import os
import sys

try:
    with open(sys.argv[1]) as handle:
        raw = json.load(handle)
except (OSError, ValueError) as error:
    print("unreadable: %s" % error)
    raise SystemExit(0)

section = raw.get(raw.get("transport") or "") or {}
if not isinstance(section, dict):
    print("transport section is missing or not an object")
    raise SystemExit(0)

for key, value in sorted(section.items()):
    text = str(value or "").strip()
    if not text:
        continue
    if "REPLACE_ME" in text:
        print("%s is still REPLACE_ME" % key)
        continue
    if not key.endswith("_file"):
        continue
    path = os.path.expanduser(text)
    if not os.path.isfile(path):
        print("%s points at %s, which does not exist" % (key, path))
        continue
    try:
        with open(path) as handle:
            body = handle.read().strip()
    except OSError as error:
        print("%s points at %s, unreadable: %s" % (key, path, error))
        continue
    if not body or "REPLACE_ME" in body:
        print("%s points at %s, which is empty" % (key, path))
NOTIFYPY
}

# ── symlinking ────────────────────────────────────────────────────────────────

link_file() {
  local src="$1" dst="$2"

  if [[ -L "$dst" ]]; then
    local current_target
    current_target="$(readlink "$dst")"
    # Normalize trailing slashes before comparing
    if [[ "${current_target%/}" == "${src%/}" ]]; then
      success "Already linked: $dst"
      return
    fi
    warn "Symlink exists but points elsewhere: $dst -> $current_target"
    if ask "  Replace?"; then
      rm -f "$dst"
      ln -s "$src" "$dst"
      success "Relinked: $dst -> $src"
    fi
  elif [[ -e "$dst" ]]; then
    warn "Real file exists: $dst"
    if ask "  Back up and replace?"; then
      local backup="${dst}.bak.$(date +%Y%m%d%H%M%S)"
      mv "$dst" "$backup"
      warn "  Backed up to $backup"
      ln -s "$src" "$dst"
      success "Linked: $dst -> $src"
    fi
  else
    # Ensure parent directory exists
    mkdir -p "$(dirname "$dst")"
    ln -s "$src" "$dst"
    success "Linked: $dst -> $src"
  fi
}

link_directory_contents() {
  local src_dir="$1" dst_dir="$2" machine="$3"
  # For directories (like .claude/skills), link each item inside individually
  mkdir -p "$dst_dir"
  for item in "$src_dir"/*; do
    [[ -e "$item" ]] || continue
    local name
    name="$(basename "$item")"
    # Untracked build cruft, never a thing to publish into ~/.claude.
    [[ "$name" == "__pycache__" ]] && continue
    should_skip "$name" "$machine" && { warn "Skipping $name (machine=$machine)"; continue; }
    link_file "$item" "$dst_dir/$name"
  done
}

tool_has_install_target() {
  local tool_dir="$1" fragment candidate
  local makefile="$tool_dir/Makefile"
  [[ -f "$makefile" ]] || return 1
  grep -qE '^install[[:space:]]*:' "$makefile" && return 0
  while IFS= read -r fragment; do
    for candidate in "$tool_dir/$fragment" "$tool_dir/../$fragment"; do
      [[ -f "$candidate" ]] && grep -qE '^install[[:space:]]*:' "$candidate" && return 0
    done
  done < <(grep -oE '[A-Za-z0-9_.-]+\.mk' "$makefile")
  return 1
}

run_tool_install() {
  local tool_dir="$1" code_bin
  code_bin="$(editor_cli)" || return 1
  if [[ -f "$tool_dir/.mise.toml" ]] && command -v mise >/dev/null 2>&1; then
    ( cd "$tool_dir" && mise exec -- make install CODE="$code_bin" 2>&1 | cat )
  else
    ( cd "$tool_dir" && make install CODE="$code_bin" )
  fi
}

EXTENSION_INSTALL_TIMEOUT="${EXTENSION_INSTALL_TIMEOUT:-180}"
STALE_STEP_BUDGET="${STALE_STEP_BUDGET:-180}"
ORG_REPO_TIMEOUT="${ORG_REPO_TIMEOUT:-120}"
PI_REPOS_TIMEOUT="${PI_REPOS_TIMEOUT:-600}"

run_with_timeout() {
  local seconds="$1"
  shift
  if command -v timeout >/dev/null 2>&1; then
    timeout "$seconds" "$@"
  elif command -v gtimeout >/dev/null 2>&1; then
    gtimeout "$seconds" "$@"
  else
    "$@"
  fi
}

extension_version() {
  local editor_bin="$1" ext="$2"
  "$editor_bin" --list-extensions --show-versions 2>/dev/null |
    awk -F@ -v id="$(tr '[:upper:]' '[:lower:]' <<<"$ext")" 'tolower($1) == id { print $2; exit }'
}

install_extension() {
  local editor_bin="$1" ext="$2"
  run_with_timeout "$EXTENSION_INSTALL_TIMEOUT" "$editor_bin" --install-extension "$ext" --force >/dev/null 2>&1 && return 0
  "$editor_bin" --list-extensions 2>/dev/null | tr '[:upper:]' '[:lower:]' |
    grep -qxF "$(tr '[:upper:]' '[:lower:]' <<<"$ext")"
}

update_kept_extensions() {
  local editor_bin="$1"
  shift
  local ext before after
  for ext in "$@"; do
    before="$(extension_version "$editor_bin" "$ext")"
    if ! install_extension "$editor_bin" "$ext"; then
      fail_step "Failed to update $ext. Retry with: $(shell_command "$(basename "$editor_bin")" --install-extension "$ext" --force)"
      continue
    fi
    after="$(extension_version "$editor_bin" "$ext")"
    if [[ -z "$before" ]]; then
      success "Installed $ext ${after:+$after}"
    elif [[ "$before" == "$after" ]]; then
      success "$ext already at $after"
    else
      success "Updated $ext $before → $after"
    fi
  done
}

mise_config_tools() {
  awk '
    FNR == 1 { in_tools = 0 }
    /^[[:space:]]*#/ { next }
    /^[[:space:]]*\[/ { in_tools = ($0 ~ /^[[:space:]]*\[tools\][[:space:]]*$/); next }
    in_tools && /=/ {
      key = $0
      sub(/[[:space:]]*=.*/, "", key)
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", key)
      gsub(/^["\047]|["\047]$/, "", key)
      if (key != "") print key
    }
  ' "$@"
}

mise_copy_runs() {
  local tool="$1" bin="" data shim
  IFS= read -r bin < <(stale_tool_bins "$tool") || true
  [[ -n "$bin" ]] || return 1
  data="$(stale_mise_data "$tool")" || return 1
  shim="$data/shims/$bin"
  if [[ ! -x "$shim" ]]; then
    shim="$(mise which "$bin" 2>/dev/null)" || return 1
  fi
  run_with_timeout 30 env PATH=/usr/bin:/bin "$shim" --version >/dev/null 2>&1
}

remove_stale_copies() {
  local machine="$1" tool="$2" line kind id version prefix path command listing step left
  shift 2
  local copies=() prunable=() steps=()
  if ! stale_mise_version_dir "$tool" >/dev/null; then
    warn "$tool has no mise copy, so other installs of it were not checked."
    STALE_LEFT+=("$tool has no mise copy, so other installs of it were not checked")
    return 0
  fi
  listing="$(stale_capture stale_copies "$tool" "$@")" || return 1
  while IFS= read -r line; do
    [[ -n "$line" ]] && copies+=("$line")
  done <<<"$listing"
  while IFS= read -r line; do
    [[ -n "$line" ]] && prunable+=("$line")
  done < <(mise ls --prunable "$tool" 2>/dev/null | awk 'NF >= 2 { print $2 }')
  [[ "${#copies[@]}" -gt 0 || "${#prunable[@]}" -gt 0 ]] || return 0

  if should_skip "stale-installs" "$machine"; then
    for line in ${copies[@]+"${copies[@]}"}; do
      IFS=$'\t' read -r kind id version prefix path <<<"$line"
      warn "Not removing $path ($id $version) on the $machine: Gaia owns the binary its services run."
    done
    [[ "${#prunable[@]}" -eq 0 ]] || warn "Not pruning old mise versions of $tool on the $machine: ${prunable[*]}"
    return 0
  fi

  if ! mise_copy_runs "$tool"; then
    warn "The mise copy of $tool does not run, so no other install of it is removed."
    for line in ${copies[@]+"${copies[@]}"}; do
      IFS=$'\t' read -r kind id version prefix path <<<"$line"
      warn "  Kept $path ($id $version)"
      STALE_LEFT+=("$path ($id $version) kept: the mise copy of $tool does not run")
    done
    if [[ "${#prunable[@]}" -gt 0 ]]; then
      warn "  Kept old mise versions of $tool: ${prunable[*]}"
      STALE_LEFT+=("old mise versions of $tool (${prunable[*]}) kept: the mise copy does not run")
    fi
    return 0
  fi

  for line in ${copies[@]+"${copies[@]}"}; do
    IFS=$'\t' read -r kind id version prefix path <<<"$line"
    command="$(stale_remove_command "$tool" "$kind" "$id" "$prefix" "$path")" || continue
    steps=()
    while IFS= read -r step; do
      steps+=("$step")
    done <<<"$command"
    for step in "${steps[@]}"; do
      [[ -f "$path" && -x "$path" && "$step" != "sudo "* ]] || break
      left=$((STALE_DEADLINE - SECONDS))
      if [[ "$left" -lt 1 ]]; then
        warn "Out of time for removals, so $path is not removed."
        break
      fi
      info "Removing $path ($kind $id $version): $step"
      run_with_timeout "$left" bash -c "$step" </dev/null || true
    done
    if [[ ! -f "$path" || ! -x "$path" ]]; then
      success "Removed $path ($id $version)"
    fi
  done

  if [[ "${#copies[@]}" -gt 0 ]]; then
    listing="$(stale_capture stale_copies "$tool" "$@")" || return 1
    while IFS=$'\t' read -r kind id version prefix path; do
      [[ -n "$path" ]] || continue
      if command="$(stale_remove_command "$tool" "$kind" "$id" "$prefix" "$path")"; then
        command="${command%%$'\n'*}"
        fail_step "$path ($kind $id $version) still shadows the mise copy of $tool. Remove it with: $command"
      elif [[ "$kind" == unknown ]]; then
        fail_step "$path shadows the mise copy of $tool, and its owner is unknown. Remove it by hand."
      else
        fail_step "$path shadows the mise copy of $tool, and belongs to $kind package $id, not to $tool. Remove one of the two by hand."
      fi
    done <<<"$listing"
  fi

  if [[ "${#prunable[@]}" -gt 0 ]]; then
    warn "Old mise versions of $tool are still installed: ${prunable[*]}"
    if ! ask "  Prune them with: mise prune --yes --tools $tool ?"; then
      STALE_LEFT+=("old mise versions of $tool (${prunable[*]}) kept. Remove them with: $(shell_command mise prune --yes --tools "$tool")")
    elif mise prune --yes --tools "$tool" && [[ -z "$(mise ls --prunable "$tool" 2>/dev/null)" ]]; then
      success "Pruned old mise versions of $tool: ${prunable[*]}"
    else
      fail_step "Old mise versions of $tool (${prunable[*]}) are still there after: $(shell_command mise prune --yes --tools "$tool")"
    fi
  fi
}

check_stale_installs() {
  local machine="$1" retry="$2" tool dir listing
  local tools=() dirs=()
  shift 2
  if [[ ! "$HOME" -ef "$(stale_account_home)" ]]; then
    warn "HOME is $HOME, not this account's home folder, so other installs of the mise tools were not checked."
    STALE_LEFT+=("HOME is not this account's home folder, so other installs of the mise tools were not checked")
    return 0
  fi
  listing="$(stale_capture mise_config_tools "$@")" || return 1
  while IFS= read -r tool; do
    [[ -n "$tool" ]] && tools+=("$tool")
  done <<<"$listing"
  listing="$(stale_capture stale_search_dirs)" || return 1
  while IFS= read -r dir; do
    [[ -n "$dir" ]] && dirs+=("$dir")
  done <<<"$listing"
  STALE_DEADLINE=$((SECONDS + STALE_STEP_BUDGET))
  for tool in ${tools[@]+"${tools[@]}"}; do
    [[ "$tool" == node ]] && continue
    run_contained "other installs of $tool" "$retry" remove_stale_copies "$machine" "$tool" "${dirs[@]}"
  done
}

report_run() {
  local line
  if [[ "${#INSTALL_FAILED[@]}" -gt 0 ]]; then
    echo ""
    error "Failed:"
    for line in "${INSTALL_FAILED[@]}"; do
      error "  $line"
    done
  fi
  if [[ "${#STALE_LEFT[@]}" -gt 0 ]]; then
    echo ""
    error "Not done — other installs of the mise tools:"
    for line in "${STALE_LEFT[@]}"; do
      error "  $line"
    done
  fi
  [[ "${#INSTALL_FAILED[@]}" -eq 0 ]]
}

record_run_result() {
  local machine="$1" state="${XDG_STATE_HOME:-$HOME/.local/state}/demeter" notify="$HOME/.claude/hooks/notify.py" list
  if [[ "${#INSTALL_FAILED[@]}" -eq 0 ]]; then
    rm -f "$state/install-failed" "$state/install-failed.notified" || true
    return 0
  fi
  list="$(printf '%s\n' "${INSTALL_FAILED[@]}")"
  { mkdir -p "$state" && printf '%s\n' "$list" >"$state/install-failed"; } 2>/dev/null || true
  if [[ -t 1 || ! -f "$notify" || "$list" == "$(cat "$state/install-failed.notified" 2>/dev/null)" ]] ||
    ! command -v python3 >/dev/null 2>&1 || should_skip "failure-ping" "$machine"; then
    return 0
  fi
  if printf '%s\n' "$list" | run_with_timeout "${NOTIFY_TIMEOUT:-60}" env -u CLAUDE_CODE_SESSION_ID -u CLAUDE_SESSION_ID \
    python3 "$notify" --ping --level failure --title "Demeter install failed on ${HOSTNAME%%.*}" --body - >/dev/null 2>&1; then
    { printf '%s\n' "$list" >"$state/install-failed.notified"; } 2>/dev/null || true
  fi
  return 0
}

install_mise_tools() {
  local tool
  local tools=()
  while IFS= read -r tool; do
    [[ -n "$tool" ]] && tools+=("$tool")
  done < <(mise_config_tools "$@")
  [[ "${#tools[@]}" -gt 0 ]] || return 0

  info "Tools: ${tools[*]}"
  mise install "${tools[@]}" 2>&1 | cat || fail_step "mise install failed. Retry with: $(shell_command mise install "${tools[@]}")"
  mise upgrade "${tools[@]}" 2>&1 | cat || fail_step "mise upgrade failed. Retry with: $(shell_command mise upgrade "${tools[@]}")"
  mise ls --current "${tools[@]}" 2>/dev/null | sed 's/^/  /' || true
}

sync_org_repo() {
  local slug="$1" dir="$2" out before after
  local url="git@github.com:$slug.git"
  if [[ ! -e "$dir" ]]; then
    if out="$(run_with_timeout "$ORG_REPO_TIMEOUT" git clone --quiet "$url" "$dir" 2>&1 </dev/null)"; then
      success "Cloned $dir"
    else
      out="${out%%$'\n'*}"
      fail_step "$dir was not cloned (${out:-no answer in ${ORG_REPO_TIMEOUT}s}). Retry with: $(shell_command git clone "$url" "$dir")"
    fi
    return 0
  fi
  if [[ ! "$(git -C "$dir" remote get-url origin 2>/dev/null)" =~ [:/]"$slug"(\.git)?$ ]]; then
    warn "Left $dir alone: it is not a clone of $slug."
    return 0
  fi
  if ! out="$(run_with_timeout "$ORG_REPO_TIMEOUT" git -C "$dir" fetch --quiet origin 2>&1 </dev/null)"; then
    out="${out%%$'\n'*}"
    fail_step "$dir was not updated (${out:-no answer in ${ORG_REPO_TIMEOUT}s}). Retry with: $(shell_command git -C "$dir" fetch origin)"
    return 0
  fi
  if [[ -n "$(git -C "$dir" status --porcelain 2>/dev/null)" ]]; then
    warn "Fetched $dir but did not move it: it has uncommitted changes."
    return 0
  fi
  before="$(git -C "$dir" rev-parse --short HEAD 2>/dev/null)" || before="-"
  if ! out="$(git -C "$dir" merge --ff-only --quiet '@{u}' 2>&1)"; then
    warn "Fetched $dir but did not move it: ${out##*$'\n'}"
    return 0
  fi
  after="$(git -C "$dir" rev-parse --short HEAD)"
  if [[ "$before" == "$after" ]]; then
    success "Current: $dir on $(git -C "$dir" branch --show-current)"
  else
    success "Updated: $dir $before → $after"
  fi
}

sync_org_repos() {
  local org="$1" home="$2" machine="$3" checkout names name
  export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=10"
  if [[ "$machine" == "pi" ]]; then
    ask "Clone and update the $org repositories with repos-sync?" || { info "Skipped."; return 0; }
    REPOS_ORG="$org" run_with_timeout "$PI_REPOS_TIMEOUT" repos-sync </dev/null ||
      warn "repos-sync exited $?, so some $org clones may be out of date."
    return 0
  fi

  checkout="$(git -C "$REPO_DIR" rev-parse --path-format=absolute --git-common-dir)"
  checkout="${checkout%/.git}"
  if [[ "$checkout" != "$home/"* ]]; then
    warn "Not cloning or updating the $org repositories: $checkout is not under $home."
    return 0
  fi
  ask "Clone the missing $org repositories into ${checkout%/*} and update the others?" || { info "Skipped."; return 0; }
  if ! names="$(run_with_timeout "$ORG_REPO_TIMEOUT" gh repo list "$org" --no-archived --limit 1000 --json name --jq '.[].name' </dev/null)" ||
    [[ -z "$names" ]]; then
    fail_step "The $org repositories could not be listed, so none was cloned or updated. Check the login with: gh auth status"
    return 0
  fi
  while IFS= read -r name <&3; do
    if [[ "${checkout%/*}/$name" == "$checkout" ]]; then
      info "Not updating $checkout: this installer runs from it."
    else
      sync_org_repo "$org/$name" "${checkout%/*}/$name"
    fi
  done 3<<<"$names"
}

# ── main ──────────────────────────────────────────────────────────────────────

main() {
  local profile_arg=""
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h|--help)
        usage
        exit 0
        ;;
      -y|--yes)
        ASSUME_YES=true
        ;;
      -*)
        error "Unknown option: $1" >&2
        usage >&2
        exit 1
        ;;
      *)
        if [[ -n "$profile_arg" ]]; then
          error "Unexpected argument: $1" >&2
          usage >&2
          exit 1
        fi
        profile_arg="$1"
        ;;
    esac
    shift
  done

  bold "\n=== Demeter Dotfile Installer ==="
  echo ""

  local profile_dir profile machine
  profile_dir="$(resolve_profile "$profile_arg")"
  profile="$(basename "$profile_dir")"
  machine="$(detect_machine)"
  enter_repo
  prevent_tool_prompts

  info "Profile        : $profile"
  info "Profile dir    : $profile_dir"
  info "Machine type   : $machine"
  info "Repo           : $REPO_DIR"
  echo ""

  # Detection failing open is not cosmetic: every :pi skip entry would miss, and
  # under -y the shell step would answer yes to an unattended package install on
  # a box whose service user has no interactive shell.
  if [[ "$profile" == *_pi && "$machine" != "pi" ]]; then
    error "Profile $profile expects a Raspberry Pi, but this machine detected as '$machine'."
    error "  /etc/rpi-issue is missing or unreadable, so every :pi skip entry would miss."
    exit 1
  fi

  if ! ask "Proceed with this configuration?"; then
    echo "Aborted."
    exit 0
  fi
  echo ""

  local user_dir="$profile_dir"
  local home="$HOME"

  # ── standard dotfiles ──────────────────────────────────────────────────────
  bold "Linking dotfiles to $home ..."

  for src in "$user_dir"/.*; do
    # Same guard, same reason as the .claude/.* loop below: with no hidden
    # entries the glob stays literal and link_file creates a dangling ".*".
    [[ -e "$src" ]] || continue
    local name
    name="$(basename "$src")"

    # skip meta entries
    [[ "$name" == "." || "$name" == ".." || "$name" == ".git" ]] && continue

    # .claude, .mise-tools.toml and .github-org get special treatment below
    [[ "$name" == ".claude" || "$name" == ".mise-tools.toml" || "$name" == ".github-org" ]] && continue

    should_skip "$name" "$machine" && { warn "Skipping $name (machine=$machine)"; continue; }
    is_rdev_managed "$name" && { warn "Skipping $name (managed by rdev, rewritten on image updates)"; continue; }

    link_file "$src" "$home/$name"
  done

  echo ""

  local shell_dir="$REPO_DIR/shell"
  if [[ -d "$shell_dir" ]] && ! should_skip "shell" "$machine"; then
    bold "Linking shared shell config ..."
    link_file "$shell_dir/terminal.zsh" "$home/.config/zsh/terminal.zsh"

    if is_rdev_managed ".config/starship.toml"; then
      warn "Skipping starship.toml (managed by rdev, rewritten on image updates)"
    else
      link_file "$shell_dir/starship.toml" "$home/.config/starship.toml"
    fi

    if is_rdev_managed ".tmux.conf"; then
      info "rdev owns ~/.tmux.conf — linking ours to ~/.tmux.conf.local, which it sources."
      link_file "$shell_dir/tmux.conf" "$home/.tmux.conf.local"
    else
      link_file "$shell_dir/tmux.conf" "$home/.tmux.conf"
    fi

    local missing_shell=()
    if [[ -x "$shell_dir/install-tools.sh" ]]; then
      while IFS= read -r shell_item; do
        [[ -n "$shell_item" ]] && missing_shell+=("$shell_item")
      done < <("$shell_dir/install-tools.sh" --check)
    fi

    if [[ "${#missing_shell[@]}" -gt 0 ]]; then
      echo ""
      printf '  %s\n' "${missing_shell[@]}"
      echo ""
      if ask "Install ${#missing_shell[@]} missing terminal tool(s)/plugin(s)?"; then
        "$shell_dir/install-tools.sh" ||
          fail_step "Terminal tools or zsh plugins are still missing. Retry with: $(shell_command "$shell_dir/install-tools.sh")"
      else
        info "Skipped. Install later with: $shell_dir/install-tools.sh"
      fi
    else
      success "Terminal tools and zsh plugins all present."
    fi
  fi

  echo ""

  local mise_srcs=("$REPO_DIR/mise/global.toml")
  if [[ -f "${mise_srcs[0]}" ]] && ! should_skip "mise" "$machine"; then
    bold "Linking mise tool config ..."
    link_file "${mise_srcs[0]}" "$home/.config/mise/conf.d/demeter.toml"
    if [[ -f "$user_dir/.mise-tools.toml" ]]; then
      link_file "$user_dir/.mise-tools.toml" "$home/.config/mise/conf.d/demeter-profile.toml"
      mise_srcs+=("$user_dir/.mise-tools.toml")
    elif [[ -L "$home/.config/mise/conf.d/demeter-profile.toml" ]]; then
      rm -f "$home/.config/mise/conf.d/demeter-profile.toml"
      success "Removed the mise tool link of another profile: $home/.config/mise/conf.d/demeter-profile.toml"
    fi
    if ! command -v mise >/dev/null 2>&1; then
      warn "mise is not installed, so the mise tools of this profile are not installed."
      info "  Install it with: curl https://mise.run | sh"
      info "  Then re-run this installer."
      STALE_LEFT+=("mise is not installed, so other installs of the mise tools were not checked")
    elif ask "Install and upgrade the mise tools of this profile?"; then
      install_mise_tools "${mise_srcs[@]}"
    else
      info "Skipped. Run later with: mise upgrade"
    fi
    if command -v mise >/dev/null 2>&1; then
      bold "Checking for other installs of the mise tools ..."
      local stale_retry
      stale_retry="$(shell_command "$REPO_DIR/install.sh" "$profile")"
      run_contained "other installs of the mise tools" "$stale_retry" check_stale_installs "$machine" "$stale_retry" "${mise_srcs[@]}"
    fi
    echo ""
  fi

  # ── .claude setup ──────────────────────────────────────────────────────────
  local claude_src="$user_dir/.claude"
  local claude_dst="$home/.claude"

  if [[ -d "$claude_src" ]]; then
    bold "Linking .claude contents to $claude_dst ..."

    # Top-level files in .claude (e.g. settings.json, CLAUDE.md)
    for src in "$claude_src"/*; do
      [[ -e "$src" ]] || continue
      local name
      name="$(basename "$src")"

      should_skip "$name" "$machine" && { warn "  Skipping $name (machine=$machine)"; continue; }

      if [[ -d "$src" ]]; then
        # For subdirectories (e.g. skills/), link each item inside
        bold "  Linking $name/ entries..."
        link_directory_contents "$src" "$claude_dst/$name" "$machine"
      elif [[ "$name" == "settings.json" ]]; then
        # Normally symlinked, so edits in ~/.claude land back in the repo and
        # stay tracked. Only a profile that actually uses __DEMETER_REPO__ has
        # to be copied, since templating cannot write through a symlink.
        if grep -q '__DEMETER_REPO__' "$src"; then
          bold "  Installing $name (with path templating)..."
          sed "s|__DEMETER_REPO__|$REPO_DIR|g" "$src" > "$claude_dst/$name"
          success "Installed: $claude_dst/$name"
        else
          link_file "$src" "$claude_dst/$name"
        fi
      else
        link_file "$src" "$claude_dst/$name"
      fi
    done

    # Hidden files inside .claude. The -e guard is load-bearing: with no hidden
    # entries the glob stays literal and link_file happily creates a dangling
    # symlink named ".*".
    for src in "$claude_src"/.*; do
      [[ -e "$src" ]] || continue
      local name
      name="$(basename "$src")"
      [[ "$name" == "." || "$name" == ".." ]] && continue
      should_skip "$name" "$machine" && { warn "  Skipping $name (machine=$machine)"; continue; }
      link_file "$src" "$claude_dst/$name"
    done

    if should_skip "settings.json" "$machine" && [[ -d "$claude_src/skills" ]]; then
      local model_source
      model_source="$(cd -P "$claude_src/skills/.." && pwd -P)/settings.json"
      if [[ -f "$model_source" ]] && command -v python3 >/dev/null 2>&1; then
        bold "  Merging model settings into $claude_dst/settings.json ..."
        local merge_out=""
        if merge_out="$(python3 "$REPO_DIR/lib/merge-claude-settings.py" "$model_source" "$claude_dst/settings.json" 2>&1)"; then
          success "  Model settings: $merge_out"
        else
          fail_step "Model settings not merged into $claude_dst/settings.json: $merge_out. Retry with: $(shell_command python3 "$REPO_DIR/lib/merge-claude-settings.py" "$model_source" "$claude_dst/settings.json")"
        fi
      fi
    fi
  fi

  local worktree_hook="$claude_dst/hooks/link-worktree-session.py"
  if [[ -x "$worktree_hook" ]]; then
    echo ""
    bold "Linking worktree sessions back to their main checkout ..."
    local backfill_out=""
    if backfill_out="$(env -i HOME="$HOME" PATH="/usr/bin:/bin" "$worktree_hook" --backfill 2>&1)"; then
      success "${backfill_out##*$'\n'}"
    else
      fail_step "The session hook $worktree_hook cannot run with a bare PATH. Install a system python3, then re-run this installer."
      info "  Hooks get a bare PATH (/usr/bin:/bin), so a python3 from mise or a"
      info "  venv is never found and the hook fails silently on every session."
      if backfill_out="$("$worktree_hook" --backfill 2>&1)"; then
        info "  Backfilled with your PATH for now: ${backfill_out##*$'\n'}"
      fi
    fi
  fi

  local notify_hook="$claude_dst/hooks/notify.py"
  local notify_example="$claude_src/notify.json.example"
  local notify_config="$claude_dst/notify.json"
  if [[ -x "$notify_hook" ]]; then
    echo ""
    bold "Setting up notifications ..."
    local staged_notify="$home/.config/nvim/notify.json"
    if [[ -f "$staged_notify" ]]; then
      install -m 600 "$staged_notify" "$notify_config"
      success "Installed: $notify_config"
    fi
    if [[ -f "$notify_example" && ! -e "$notify_config" ]]; then
      install -m 600 "$notify_example" "$notify_config"
      success "Created: $notify_config"
    fi
    if ! env -i HOME="$HOME" PATH="/usr/bin:/bin" "$notify_hook" --away status >/dev/null 2>&1; then
      fail_step "The notify hook $notify_hook cannot run with a bare PATH. Install a system python3, then re-run this installer."
    elif unresolved="$(notify_unresolved "$notify_config")" && [[ -n "$unresolved" ]]; then
      info "Notifications are installed but dormant until you resolve:"
      info "  $notify_config"
      sed 's/^/    /' <<<"$unresolved"
      info "  Then check it with: ~/.claude/hooks/notify.py --test"
    else
      success "Notifications configured. Verify with: ~/.claude/hooks/notify.py --test"
    fi
  fi

  local restate_hook="$claude_dst/hooks/advisor-restate.py"
  if [[ -x "$restate_hook" ]] && ! env -i HOME="$HOME" PATH="/usr/bin:/bin" "$restate_hook" --check >/dev/null 2>&1; then
    fail_step "The advisor restatement hook $restate_hook cannot run with a bare PATH. Install a system python3, then re-run this installer."
  fi

  local env_script="$claude_dst/scripts/skill-env.sh"
  local env_example="$claude_src/environment.json.example"
  local env_config="$claude_dst/environment.json"
  if [[ -x "$env_script" ]]; then
    echo ""
    bold "Setting up the skill environment ..."
    if [[ -f "$env_example" && ! -e "$env_config" ]]; then
      install -m 644 "$env_example" "$env_config"
      success "Created: $env_config"
    fi
    local env_out
    if env_out="$("$env_script" check 2>&1)"; then
      if grep -q 'MISSING' <<<"$env_out"; then
        warn "The forge API script the skills expect is not installed:"
        grep 'MISSING' <<<"$env_out" | sed 's/^/    /'
      else
        success "Skill environment resolved. Review it with: ~/.claude/scripts/skill-env.sh check"
      fi
    else
      warn "skill-env.sh could not read $env_config:"
      sed 's/^/    /' <<<"$env_out"
      info "  The skills still run on built-in defaults; fix or delete the file."
    fi
  fi

  local staged_secrets="$home/.config/nvim/.secrets"
  if [[ -f "$staged_secrets" ]]; then
    bold "Merging staged secrets into $home/.secrets ..."
    local secrets_out=""
    if ! command -v python3 >/dev/null 2>&1; then
      fail_step "Staged secrets not merged into $home/.secrets: python3 is not installed. Install python3, then re-run this installer."
    elif secrets_out="$(python3 "$REPO_DIR/lib/merge-staged-secrets.py" "$staged_secrets" "$home/.secrets" 2>&1)"; then
      success "  Secrets: $secrets_out"
    else
      fail_step "Staged secrets not merged into $home/.secrets: $secrets_out. Retry with: $(shell_command python3 "$REPO_DIR/lib/merge-staged-secrets.py" "$staged_secrets" "$home/.secrets")"
    fi
  fi

  if ! should_skip "fable-consent" "$machine" && command -v python3 >/dev/null 2>&1; then
    bold "Recording Fable usage consent ..."
    local consent_out=""
    if consent_out="$(python3 "$REPO_DIR/lib/seed-fable-consent.py" "$home/.claude.json" 2>&1)"; then
      success "  Fable consent: $consent_out"
    else
      fail_step "Fable consent not recorded in $home/.claude.json: $consent_out. Retry with: $(shell_command python3 "$REPO_DIR/lib/seed-fable-consent.py" "$home/.claude.json")"
    fi
  fi

  if ! should_skip "gh-auth" "$machine" && command -v python3 >/dev/null 2>&1; then
    bold "Logging gh in to github.com ..."
    local gh_auth_out=""
    if gh_auth_out="$(python3 "$REPO_DIR/lib/seed-gh-auth.py" "$home" 2>&1)"; then
      success "  gh: $gh_auth_out"
    else
      fail_step "gh not logged in to github.com: $gh_auth_out. Retry with: $(shell_command python3 "$REPO_DIR/lib/seed-gh-auth.py" "$home")"
    fi
  fi

  if ! should_skip "git-credential" "$machine" && command -v python3 >/dev/null 2>&1; then
    bold "Setting gh as git's credential helper for github.com ..."
    local git_credential_out=""
    if git_credential_out="$(python3 "$REPO_DIR/lib/seed-gh-auth.py" --git "$home" 2>&1)"; then
      success "  git: $git_credential_out"
    else
      fail_step "git does not use gh for github.com: $git_credential_out. Retry with: $(shell_command python3 "$REPO_DIR/lib/seed-gh-auth.py" --git "$home")"
    fi
  fi

  # ── vendor skills (_vendor/skills.txt) ─────────────────────────────────────
  local vendor_manifest="$REPO_DIR/_vendor/skills.txt"
  local vendor_cache="$REPO_DIR/_vendor/.cache"
  if [[ -f "$vendor_manifest" ]]; then
    bold "Fetching the latest vendor skills ..."
    local url revs before after
    while IFS= read -r url <&3; do
      if revs="$(vendor_sync_repo "$vendor_manifest" "$vendor_cache" "$url")"; then
        read -r before after <<<"$revs"
        if [[ "$before" == "$after" ]]; then
          success "Current: $url @ $after"
        else
          success "Updated: $url $before → $after"
        fi
      else
        warn "Could not fetch $url — keeping the copy already fetched, if any."
      fi
    done 3< <(vendor_repo_urls "$vendor_manifest")

    local name status src wanted=" "
    mkdir -p "$claude_dst/skills"
    while read -r name status src <&3; do
      should_skip "$name" "$machine" && { warn "Skipping $name (machine=$machine)"; continue; }
      case "$status" in
        collides) warn "Skipping vendor skill $name — the profile ships a skill with that name." ;;
        missing) fail_step "Vendor skill $name was not fetched and has no earlier copy, so nothing was linked. Check its row in _vendor/skills.txt, then re-run this installer." ;;
        ready)
          wanted+="$name "
          if [[ -L "$claude_dst/skills/$name" && "$(readlink "$claude_dst/skills/$name")" == "$REPO_DIR/"* &&
                "$(readlink "$claude_dst/skills/$name")" != "$src" ]]; then
            rm -f "$claude_dst/skills/$name"
          fi
          link_file "$src" "$claude_dst/skills/$name"
          ;;
      esac
    done 3< <(vendor_plan "$vendor_manifest" "$vendor_cache" "$profile_dir/.claude/skills")

    local existing
    for existing in "$claude_dst/skills"/*; do
      [[ -L "$existing" && "$(readlink "$existing")" == "$vendor_cache/"* ]] || continue
      [[ "$wanted" == *" $(basename "$existing") "* ]] && continue
      warn "Removing vendor skill no longer installed: $existing"
      rm -f "$existing"
    done
  fi

  # ── shared tools (e.g. worktree-sync editor extension) ─────────────────────
  # Profile-independent projects that live at the repo root and are linked into
  # ~/.claude/tools/. Linking only makes the source available, so a tool that
  # exposes an `install` target is then offered a build: the symlink gives no
  # signal that an already-installed artefact is older than the source.
  local tools_dir="$REPO_DIR/tools"
  if [[ -d "$tools_dir" ]] && ! should_skip "tools" "$machine"; then
    bold "Linking shared tools to $claude_dst/tools ..."
    link_directory_contents "$tools_dir" "$claude_dst/tools" "$machine"

    local buildable=()
    for tool_path in "$tools_dir"/*/; do
      [[ -d "$tool_path" ]] || continue
      local tool_name
      tool_name="$(basename "$tool_path")"
      should_skip "$tool_name" "$machine" && continue
      tool_has_install_target "$tool_path" && buildable+=("$tool_name")
    done

    if [[ "${#buildable[@]}" -gt 0 ]]; then
      echo ""
      if ! editor_cli_available; then
        warn "No working VS Code CLI found — not installing: ${buildable[*]+${buildable[*]}}"
        info "  Looked on PATH, in the macOS app bundle, and under ~/.vscode-server."
        [[ "$machine" == "linux" ]] && \
          info "  Over Remote-SSH, UI-only extensions install on the client machine."
      elif ask "Build and install shared tools into the editor (${buildable[*]+${buildable[*]}})?"; then
        for tool_name in "${buildable[@]+"${buildable[@]}"}"; do
          bold "Installing $tool_name ..."
          local ext_id=""
          ext_id="$(tool_extension_id "$tools_dir/$tool_name")" || ext_id=""
          if ! run_tool_install "$tools_dir/$tool_name"; then
            fail_step "Failed to install $tool_name. Retry with: $(shell_command make -C "$tools_dir/$tool_name" install CODE="$(editor_cli)")"
          elif [[ -n "$ext_id" ]] && ! editor_has_extension "$ext_id"; then
            fail_step "$tool_name built, but $ext_id is not registered with $(editor_cli). Retry with: $(shell_command make -C "$tools_dir/$tool_name" install CODE="$(editor_cli)")"
          else
            success "Installed $tool_name"
          fi
        done
        if pgrep -f "MacOS/Code$|/usr/share/code/code|Code Helper" >/dev/null 2>&1; then
          echo ""
          warn "VS Code is RUNNING. It loads extensions only at window start, so the"
          warn "build you just installed is NOT active in any open window."
          warn "Run 'Developer: Reload Window' in each window, or it changes nothing."
        else
          info "Reload VS Code (Developer: Reload Window) to pick up the new build."
        fi
      else
        info "Skipped. Install later with: make -C $tools_dir/<tool> install"
      fi
    fi
  fi

  # ── vscode settings ────────────────────────────────────────────────────────
  # Profile-independent, like tools/. settings.json is symlinked wholesale so
  # every machine renders identically. VS Code writes through the symlink, so
  # a setting changed from the UI lands in the repo as a tracked diff.
  local vscode_src="$REPO_DIR/vscode/settings.json"
  if [[ -f "$vscode_src" ]] && ! should_skip "vscode" "$machine"; then
    bold "Linking VS Code settings ..."
    # Collect the paths up front. link_file prompts on its own stdin, so it must
    # not run inside a loop that is itself being fed from a redirect.
    local editor_dirs=()
    while IFS= read -r editor_dir; do
      [[ -d "$editor_dir" ]] && editor_dirs+=("$editor_dir")
    done < <(vscode_user_dirs "$machine")

    local linked_editor=false
    for editor_dir in "${editor_dirs[@]+"${editor_dirs[@]}"}"; do
      link_file "$vscode_src" "$editor_dir/settings.json"
      linked_editor=true
    done

    if [[ "$linked_editor" == false ]]; then
      warn "No editor settings directory found — launch VS Code once, then re-run."
      if [[ "$machine" == "linux" ]]; then
        info "  Over Remote-SSH the theme comes from the client machine, not this one."
      fi
    fi
    echo ""
  fi

  local stale_keys_sweep="$REPO_DIR/vscode/strip-stale-peacock-keys.sh"
  if [[ -x "$stale_keys_sweep" ]] && ! should_skip "vscode" "$machine"; then
    bold "Checking workspace color overrides ..."
    local sweep_args=(--quiet)
    [[ "$ASSUME_YES" == true ]] && sweep_args+=(--yes)
    if ! "$stale_keys_sweep" "${sweep_args[@]}"; then
      fail_step "The workspace color sweep failed. Retry with: $(shell_command "$stale_keys_sweep")"
    fi
    echo ""
  fi

  local git_ignore_src="$REPO_DIR/git/ignore"
  if [[ -f "$git_ignore_src" ]] && ! should_skip "gitignore" "$machine"; then
    bold "Linking global git ignore ..."
    local git_ignore_dst
    git_ignore_dst="$(git_excludes_path)"
    if is_rdev_managed "${git_ignore_dst#"$home"/}"; then
      warn "Skipping ${git_ignore_dst/#$home/\~} — rdev manages it."
      info "  Add the contents of git/ignore there by hand."
    else
      link_file "$git_ignore_src" "$git_ignore_dst"
      if git_ignores_probe ".vscode/settings.json"; then
        success "Verified: git ignores .vscode/settings.json in every repo here."
      else
        fail_step "git is not reading ${git_ignore_dst/#$home/\~}. Check it with: git config --global core.excludesFile"
      fi
    fi
    echo ""
  fi

  local machine_settings_src="$REPO_DIR/vscode/machine-settings.json"
  if [[ -f "$machine_settings_src" && "$machine" == "linux" ]] && ! should_skip "vscode" "$machine"; then
    bold "Linking VS Code Remote-SSH machine settings ..."
    local machine_settings_dst="$home/.vscode-server/data/Machine/settings.json"
    local wrapper_path="$REPO_DIR/vscode/claude-wrapper.sh"
    local committed_wrapper rendered_settings
    committed_wrapper="$(machine_wrapper_setting "$machine_settings_src")" || committed_wrapper=""
    if [[ ! -x "$wrapper_path" ]]; then
      fail_step "$wrapper_path is missing or not executable, so Claude Code cannot start in the editor. Update the clone with: git -C $(shell_command "$REPO_DIR") pull"
    elif [[ "$committed_wrapper" == "$wrapper_path" ]]; then
      link_file "$machine_settings_src" "$home/.vscode-server/data/Machine/settings.json"
    elif rendered_settings="$(render_machine_settings "$machine_settings_src" "$wrapper_path")"; then
      warn "vscode/machine-settings.json names ${committed_wrapper:-no wrapper}, not $wrapper_path"
      mkdir -p "$(dirname "$machine_settings_dst")"
      if [[ -f "$machine_settings_dst" && ! -L "$machine_settings_dst" && "$(cat "$machine_settings_dst")" == "$rendered_settings" ]]; then
        success "Already written: $machine_settings_dst"
      else
        if [[ -e "$machine_settings_dst" || -L "$machine_settings_dst" ]]; then
          mv "$machine_settings_dst" "${machine_settings_dst}.bak.$(date +%Y%m%d%H%M%S)"
        fi
        printf '%s\n' "$rendered_settings" > "$machine_settings_dst"
        success "Wrote $machine_settings_dst with the wrapper at $wrapper_path"
      fi
    else
      fail_step "Could not write $machine_settings_dst for the wrapper at $wrapper_path. Install python3, then re-run this installer."
    fi
    echo ""
  fi

  # ── vscode extensions ──────────────────────────────────────────────────────
  # settings.json can name a theme, but a theme only exists once its extension
  # is installed — VS Code falls back silently otherwise. Installing is additive:
  # an extension missing from the list is never removed from the machine.
  # Refresh the list from a machine with `vscode/sync-extensions.sh`.
  local ext_list="$REPO_DIR/vscode/extensions.txt"
  if [[ -f "$ext_list" ]] && ! should_skip "vscode" "$machine"; then
    local wanted=()
    while IFS= read -r wanted_ext; do
      wanted+=("$wanted_ext")
    done < <(read_extension_list "$ext_list")

    if [[ "${#wanted[@]}" -gt 0 ]]; then
      bold "Checking VS Code extensions ..."
      if ! editor_cli_available; then
        warn "No VS Code CLI found — skipping ${#wanted[@]} extension(s)."
        info "  Enable it with \"Shell Command: Install 'code' command in PATH\"."
        if [[ "$machine" == "linux" ]]; then
          info "  Over Remote-SSH, UI extensions install on the client machine."
        fi
      else
        local editor_bin installed_exts missing_exts=()
        editor_bin="$(editor_cli)"
        installed_exts="$("$editor_bin" --list-extensions 2>/dev/null | tr '[:upper:]' '[:lower:]')"

        for wanted_ext in "${wanted[@]}"; do
          if ! grep -qxF "$(echo "$wanted_ext" | tr '[:upper:]' '[:lower:]')" <<<"$installed_exts"; then
            missing_exts+=("$wanted_ext")
          fi
        done

        if [[ "${#missing_exts[@]}" -eq 0 ]]; then
          success "All ${#wanted[@]} extension(s) already installed."
        else
          echo ""
          printf '  %s\n' "${missing_exts[@]}"
          echo ""
          if ask "Install ${#missing_exts[@]} missing extension(s)?"; then
            for wanted_ext in "${missing_exts[@]}"; do
              if install_extension "$editor_bin" "$wanted_ext"; then
                success "Installed $wanted_ext"
              else
                fail_step "Failed to install $wanted_ext. Retry with: $(shell_command "$(basename "$editor_bin")" --install-extension "$wanted_ext")"
              fi
            done
            info "Reload VS Code (Developer: Reload Window) to pick them up."
          else
            info "Skipped."
          fi
        fi

        local kept=()
        while IFS= read -r kept_ext; do
          kept+=("$kept_ext")
        done < <(read_extension_list "$REPO_DIR/vscode/extensions-keep-updated.txt")
        if [[ "${#kept[@]}" -gt 0 ]]; then
          echo ""
          printf '  %s\n' "${kept[@]}"
          echo ""
          if ask "Update ${#kept[@]} kept-updated extension(s) to the latest version?"; then
            update_kept_extensions "$editor_bin" "${kept[@]}"
            info "Reload VS Code (Developer: Reload Window) to pick up an update."
          else
            info "Skipped."
          fi
        fi
      fi
      echo ""
    fi
  fi

  # ── clean stale skill symlinks ───────────────────────────────────────────
  # Remove symlinks in ~/.claude/skills that point into this repo but whose
  # target no longer exists (e.g. a skill was renamed or deleted). Iterate over
  # ALL entries — not just ones that resolve to a directory — so that BROKEN
  # symlinks (whose target was renamed away) are caught too. A trailing-slash
  # glob (*/) would silently skip them.
  if [[ -d "$claude_dst/skills" ]]; then
    bold "Cleaning stale skill symlinks..."
    for existing in "$claude_dst/skills"/*; do
      # Only touch symlinks — never real files/dirs the user created.
      [[ -L "$existing" ]] || continue

      local link_target
      link_target="$(readlink "$existing")"

      # Remove only if it points into our repo AND the target no longer exists.
      # For a symlink, `-e` follows the link, so `! -e` is true when it dangles.
      if [[ "$link_target" == "$REPO_DIR/"* && ! -e "$existing" ]]; then
        warn "Removing stale symlink: $existing -> $link_target"
        rm -f "$existing"
        continue
      fi

      # A skill directory with no SKILL.md is not a skill. This is the shape a
      # deleted skill leaves behind when an earlier run created a gitignored data
      # directory inside it: git removes the tracked SKILL.md on pull but leaves
      # the directory, so the symlink still resolves and the dangling test above
      # never fires. Claude Code then lists a skill it cannot load.
      if [[ "$link_target" == "$REPO_DIR/"* && -d "$existing" && ! -f "$existing/SKILL.md" ]]; then
        warn "Removing symlink to a skill with no SKILL.md: $existing -> $link_target"
        rm -f "$existing"
        # Reclaim the leftover only when it holds no files at all, anywhere. That
        # is exactly the empty data directory a previous run created; anything a
        # human put there keeps the directory and gets reported instead.
        if [[ -z "$(find "$link_target" -type f -print -quit 2>/dev/null)" ]]; then
          rm -rf "$link_target"
          info "Reclaimed empty skill directory: $link_target"
        else
          warn "Left $link_target in place — it still holds files"
        fi
      fi
    done
  fi

  # ── ensure data directories for skills that accumulate context ───────────
  local skill_name skill_dir data_dir
  for skill_name in reflect-self reflect-peer; do
    skill_dir="$claude_dst/skills/$skill_name"
    data_dir="$skill_dir/context"
    if [[ -d "$skill_dir" && ! -d "$data_dir" ]]; then
      mkdir -p "$data_dir"
      success "Created data directory: $data_dir"
    fi
  done

  local org_file="$user_dir/.github-org"
  if [[ -f "$org_file" ]]; then
    echo ""
    bold "Cloning and updating the organization's repositories ..."
    run_contained "the organization's repositories" "$(shell_command "$REPO_DIR/install.sh" "$profile")" \
      sync_org_repos "$(<"$org_file")" "$home" "$machine"
  fi

  local transform_check="$REPO_DIR/profiles/check-transform.py"
  if [[ -f "$transform_check" ]] && command -v python3 >/dev/null 2>&1; then
    echo ""
    bold "Checking profile drift ..."
    if ! python3 "$transform_check" check --warn-only --quiet; then
      warn "Drift check failed to run. Try: python3 profiles/check-transform.py check"
    fi
  fi

  record_run_result "$machine"
  if ! report_run; then
    echo ""
    error "Finished, but ${#INSTALL_FAILED[@]} step(s) failed. Fix each one above, then re-run this installer."
    exit 1
  fi

  echo ""
  success "Done! You may need to restart your shell for changes to take effect."
}

main "$@"
