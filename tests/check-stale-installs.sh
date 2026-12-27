#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-stale-installs drives lib/stale.sh and the stale-install step of
install.sh against planted fake installs in a scratch tree, with stubbed mise,
npm, brew, pipx, uv, cargo, dpkg-query and sudo, and asserts:

  1. every directory searched and every path or prefix found is inside the
     scratch tree, checked before every scenario that can remove anything
  2. each owner is named from its path: npm globals under any prefix, a
     Homebrew cask or formula, Claude's native installer, pipx, uv tool,
     cargo, an apt package and a loose regular file in a user bin directory,
     with the version where the owner records one
  3. a VS Code bundle, a pnpm copy and any other mise data dir's install of
     the tool, with or without a "mise" path segment, are unknown; npm
     globals under a mise, nvm or asdf node stay removable
  4. the tool's own mise versions, old or current, and mise's shims are not
     reported
  5. with no prompt, every copy owned by the tool's own package and every
     loose file it can write is removed, a loose file by a move to
     <path>.stale, and old mise versions are pruned when the prune is accepted
  6. a copy it cannot remove is a failed step: an unknown owner, another
     package's copy such as the desktop claude cask, and an apt package or a
     file in a read-only directory, whose sudo command is printed, never run
  7. a formula whose uninstall is refused is unlinked; one that survives both
     commands, like an npm remover that exits 0 and leaves the copy, is a
     failed step with its command
  8. when the mise copy does not run, nothing is removed or pruned, and that
     is warned about at once
  9. on the Pi, with a mise copy, nothing is removed or pruned and nothing is
     listed or failed
 10. with no other copy, a declined prune is listed with its command, and the
     report passes
 11. a tool with no mise copy is warned about and listed as not checked, on
     the Pi too, nothing is removed, and the report passes
 12. install.sh runs the check outside the install-and-upgrade prompt, so a
     declined prompt still detects stale copies
 13. the check skips node, which the npm: tools need, so a Homebrew node is
     never reported; every other tool is still checked, and a config whose
     last tool is node does not abort the step under `set -e`; the tools of a
     profile's own file are checked with the shared ones
 14. a scan that stops (an unset variable in the classifier, an exit 0
     after the first bin name, or a row with no known owner) is one failed
     step for that tool, nothing is removed, the next tool is still checked
     and the later steps run
 15. a remover that exits 1 leaves a failed step with its command, and a
     remover that hangs is killed when the removal budget runs out
 16. with a HOME that is not the account's home folder, the step searches,
     removes and prunes nothing; one warning and one listed line say so, and
     the report passes. With the account's home folder, reached through a
     symlink too, the same step removes
 17. the account's home folder comes from the system, whatever HOME is, under
     each bash on the machine and in the strict mode install.sh sets
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-stale-installs.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(realpath "$(mktemp -d)")"
trap 'chmod -R u+w "$scratch"; rm -rf "$scratch"' EXIT

FAIL=0
check() {
  if [[ "$2" == ok ]]; then
    echo "  ok   — $1"
  else
    echo "  FAIL — $1"
    FAIL=1
  fi
}

exe() {
  mkdir -p "$(dirname "$1")"
  printf '#!/bin/sh\n%s\n' "$2" >"$1"
  chmod +x "$1"
}

npm_package() {
  local prefix="$1"
  mkdir -p "$prefix/lib/node_modules/@anthropic-ai/claude-code/bin" "$prefix/bin"
  printf '{\n  "name": "@anthropic-ai/claude-code",\n  "version": "%s"\n}\n' "$2" \
    >"$prefix/lib/node_modules/@anthropic-ai/claude-code/package.json"
  exe "$prefix/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe" "echo $2"
  ln -s ../lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe "$prefix/bin/claude"
}

npm_stub() {
  exe "$1" "echo \"\$0 \$*\" >>\"$2/npm.log\"
[ -n \"\${STUB_NPM_NOOP:-}\" ] && exit 0
if [ \"\$3\" = --prefix ]; then prefix=\"\$4\"; pkg=\"\$5\"; else prefix=\"\$(cd \"\$(dirname \"\$0\")/..\" && pwd)\"; pkg=\"\$3\"; fi
rm -rf \"\$prefix/lib/node_modules/\$pkg\" \"\$prefix/bin/claude\""
}

linked() {
  exe "$1/$2" "echo $3"
  mkdir -p "$1/bin"
  ln -s "../$2" "$1/bin/claude"
}

plant() {
  local root="$1" home="$1/home" data="$1/home/.local/share/mise"
  exe "$data/installs/claude-code/9.9.9/claude" "echo 9.9.9"
  exe "$data/installs/claude-code/9.9.8/claude" "echo 9.9.8"
  ln -s ./9.9.9 "$data/installs/claude-code/latest"
  exe "$data/shims/claude" "exec \"$data/installs/claude-code/9.9.9/claude\" \"\$@\""

  npm_package "$data/installs/node/22" 2.1.100
  npm_stub "$data/installs/node/22/bin/npm" "$root"
  npm_package "$root/hb" 2.1.241
  npm_stub "$root/hb/bin/npm" "$root"
  npm_package "$home/.npm-global" 2.1.150
  npm_stub "$root/tools/npm" "$root"

  linked "$root/brew" Caskroom/claude-code/2.1.200/claude 2.1.200
  exe "$root/brew/bin/brew" "echo \"brew \$*\" >>\"$root/brew.log\"
[ \"\$*\" = 'uninstall --cask claude-code' ] && rm -rf \"$root/brew/bin/claude\" \"$root/brew/Caskroom/claude-code\"
exit 0"
  linked "$root/desk" Caskroom/claude/1.0/claude desktop
  linked "$root/cellar" Cellar/claude-code/2.0.5/bin/claude 2.0.5
  exe "$root/cellar/bin/brew" "echo \"brew \$*\" >>\"$root/brew.log\"
[ -n \"\${STUB_BREW_HANG:-}\" ] && exec sleep 30
[ -n \"\${STUB_BREW_NOOP:-}\" ] && exit 0
case \"\$1\" in
  uninstall) [ -n \"\${STUB_BREW_DEPENDENTS:-}\" ] && { echo 'Refusing to uninstall: required by other' >&2; exit 1; }
    rm -rf \"$root/cellar/Cellar/claude-code\" \"$root/cellar/bin/claude\" ;;
  unlink) rm -f \"$root/cellar/bin/claude\" ;;
esac"

  exe "$home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary/claude" "echo bundle"
  exe "$home/.local/share/claude/versions/2.0.0" "echo 2.0.0"
  mkdir -p "$home/.local/bin"
  ln -s "$home/.local/share/claude/versions/2.0.0" "$home/.local/bin/claude"
  exe "$home/Library/pnpm/claude" "echo pnpm"

  exe "$root/other/.local/share/mise/installs/claude-code/2.1.1/claude" "echo 2.1.1"
  npm_package "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3" 1.2.3
  npm_package "$home/.nvm/versions/node/20" 2.1.20
  npm_stub "$home/.nvm/versions/node/20/bin/npm" "$root"
  npm_package "$home/.asdf/installs/nodejs/20" 2.1.21
  npm_stub "$home/.asdf/installs/nodejs/20/bin/npm" "$root"

  linked "$root/pipx" venvs/claude-code/bin/claude pipx
  exe "$root/tools/pipx" "echo \"pipx \$*\" >>\"$root/tools.log\"
[ -n \"\${STUB_PIPX_FAIL:-}\" ] && exit 1
rm -rf \"$root/pipx/venvs/\$2\" \"$root/pipx/bin/claude\""
  linked "$root/uv" tools/claude-code/bin/claude uv
  exe "$root/tools/uv" "echo \"uv \$*\" >>\"$root/tools.log\"
rm -rf \"$root/uv/tools/\$3\" \"$root/uv/bin/claude\""
  exe "$home/.cargo/bin/claude" "echo cargo"
  printf '[v1]\n"claude-code 0.3.0 (registry+crates)" = ["claude"]\n' >"$home/.cargo/.crates.toml"
  exe "$root/tools/cargo" "echo \"cargo \$*\" >>\"$root/tools.log\"
rm -f \"$home/.cargo/bin/claude\""
  exe "$root/apt/bin/claude" "echo apt"
  exe "$root/tools/dpkg-query" "case \"\$2\" in
  \"$root\"/apt/*) echo \"claude-code:amd64, other: \$2\" ;;
  *) echo \"dpkg-query: no path found matching pattern \$2\" >&2; exit 1 ;;
esac"
  exe "$root/tools/sudo" "echo \"sudo \$*\" >>\"$root/sudo.log\"
exit 1"
  exe "$home/go/bin/claude" "echo go"
  exe "$home/bin/claude" "echo locked"
  chmod 555 "$home/bin"
}

search_dirs() {
  local root="$1" home="$1/home" data="$1/home/.local/share/mise"
  printf '%s\n' \
    "$data/installs/node/22/bin" "$root/hb/bin" "$home/.npm-global/bin" \
    "$root/brew/bin" "$root/desk/bin" \
    "$home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary" \
    "$home/.local/bin" "$home/Library/pnpm" \
    "$data/installs/claude-code/9.9.8" "$data/shims" "$data/installs/claude-code/9.9.9" \
    "$root/other/.local/share/mise/installs/claude-code/2.1.1" \
    "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/bin" \
    "$home/.nvm/versions/node/20/bin" "$home/.asdf/installs/nodejs/20/bin" \
    "$root/cellar/bin" "$root/pipx/bin" "$root/uv/bin" "$home/.cargo/bin" \
    "$root/apt/bin" "$home/go/bin" "$home/bin"
}

{
  cat <<'STUBS'
set -euo pipefail
root="$1" machine="$2" answer="$3"
shift 3
export HOME="$root/home"
export PATH="$root/tools:/usr/bin:/bin"
unset CARGO_HOME XDG_STATE_HOME
stub_data="$HOME/.local/share/mise"
info() { echo "info:$*"; }
warn() { echo "warn:$*"; }
error() { :; }
success() { :; }
bold() { :; }
ask() { echo "asked:$1"; [[ "$answer" == yes ]]; }
mise() {
  case "$1 $2" in
    "where claude-code") [[ -z "${STUB_NO_MISE:-}" ]] || return 1; echo "$stub_data/installs/claude-code/latest" ;;
    "bin-paths claude-code") echo "$stub_data/installs/claude-code/latest" ;;
    "which claude") echo "$stub_data/installs/claude-code/9.9.9/claude" ;;
    "ls --prunable") if [[ "$3" == claude-code && -d "$stub_data/installs/claude-code/9.9.8" ]]; then echo "claude-code  9.9.8"; fi ;;
    "prune --yes") rm -rf "$stub_data/installs/claude-code/9.9.8" ;;
  esac
  return 0
}
STUBS
  echo "source '$REPO_DIR/lib/stale.sh'"
  cat <<'FAULTS'
case "${FAULT:-}" in
  garbage) stale_classify() { printf 'nonsense\n'; } ;;
  classify) stale_classify() { printf '%s\n' "$fault_unset"; } ;;
  bins) stale_tool_bins() { echo claude; exit 0; } ;;
esac
FAULTS
  sed -n '/^SKIP_LIST=($/,/^)$/p' "$REPO_DIR/install.sh"
  for fn in shell_command fail_step run_contained_save run_contained should_skip run_with_timeout mise_config_tools mise_copy_runs remove_stale_copies check_stale_installs report_run; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
STALE_LEFT=()
INSTALL_FAILED=()
if [[ "$machine" == detect ]]; then
  stale_copies claude-code "$@"
  exit 0
fi
STALE_STEP_BUDGET="${STALE_STEP_BUDGET:-180}"
if [[ -n "${STEP_TOOLS:-}" ]]; then
  step_dirs=("$@")
  stale_search_dirs() {
    echo searched >>"$root/search.log"
    printf '%s\n' "${step_dirs[@]}"
  }
  if [[ -n "${ACCOUNT_HOME:-}" ]]; then
    stale_account_home() { echo "$ACCOUNT_HOME"; }
  fi
  run_contained "other installs of the mise tools" retry-here check_stale_installs "$machine" retry-here "$STEP_TOOLS"
else
  STALE_DEADLINE=$((SECONDS + STALE_STEP_BUDGET))
  run_contained "other installs of claude-code" retry-here remove_stale_copies "$machine" claude-code "$@"
fi
if [[ -n "${FAULT:-}" ]]; then
  run_contained "other installs of gh" retry-here remove_stale_copies "$machine" gh "$@"
fi
echo "later:ran"
for line in ${STALE_LEFT[@]+"${STALE_LEFT[@]}"}; do echo "left:$line"; done
for line in ${INSTALL_FAILED[@]+"${INSTALL_FAILED[@]}"}; do echo "failed:$line"; done
if report_run >/dev/null; then echo "report:0"; else echo "report:1"; fi
DRIVE
} >"$scratch/drive.sh"

inside() {
  local field
  for field in "$@"; do
    [[ "$field" == "-" || "$field" == "$scratch/"* ]] || return 1
  done
}

drive() {
  local root="$1" dirs=() dir prefix path
  shift
  while IFS= read -r dir; do
    inside "$dir" || { echo "FAIL — refusing: $dir is outside the scratch tree" >&2; exit 1; }
    dirs+=("$dir")
  done < <(search_dirs "$root")
  while IFS=$'\t' read -r _ _ _ prefix path; do
    inside "$prefix" "$path" || { echo "FAIL — refusing: $path is outside the scratch tree" >&2; exit 1; }
  done < <(env -u FAULT "$BASH" "$scratch/drive.sh" "$root" detect - "${dirs[@]}")
  "$BASH" "$scratch/drive.sh" "$root" "$@" "${dirs[@]}" 2>&1
}

exists() { [[ -e "$1" || -L "$1" ]]; }
count() { grep -c -- "$1" <<<"$2" || true; }

root="$scratch/detect"
plant "$root"
detected="$(drive "$root" detect -)"
safe=ok
while IFS= read -r dir; do inside "$dir" || safe=bad; done < <(search_dirs "$root")
while IFS=$'\t' read -r _ _ _ prefix path; do
  inside "$prefix" "$path" || safe=bad
done <<<"$detected"
check "every searched directory, prefix and path is inside the scratch tree" "$safe"
if [[ "$safe" != ok ]]; then
  echo "refusing to drive removals outside the scratch tree"
  exit 1
fi

home="$root/home"
data="$home/.local/share/mise"
expect_line() {
  local want="$1" label
  label="${want//$root\//}"
  label="found: ${label//$'\t'/ | }"
  if grep -qxF "$want" <<<"$detected"; then check "$label" ok; else check "$label" bad; fi
}
row() {
  local IFS=$'\t'
  echo "$*"
}
expect_line "$(row npm @anthropic-ai/claude-code 2.1.100 "$data/installs/node/22" "$data/installs/node/22/bin/claude")"
expect_line "$(row npm @anthropic-ai/claude-code 2.1.241 "$root/hb" "$root/hb/bin/claude")"
expect_line "$(row npm @anthropic-ai/claude-code 2.1.150 "$home/.npm-global" "$home/.npm-global/bin/claude")"
expect_line "$(row cask claude-code 2.1.200 "$root/brew" "$root/brew/bin/claude")"
expect_line "$(row cask claude 1.0 "$root/desk" "$root/desk/bin/claude")"
expect_line "$(row formula claude-code 2.0.5 "$root/cellar" "$root/cellar/bin/claude")"
expect_line "$(row native claude 2.0.0 "$home/.local/share/claude" "$home/.local/bin/claude")"
expect_line "$(row unknown - '?' - "$home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary/claude")"
expect_line "$(row unknown - '?' - "$home/Library/pnpm/claude")"
expect_line "$(row unknown - '?' - "$root/other/.local/share/mise/installs/claude-code/2.1.1/claude")"
expect_line "$(row unknown - '?' - "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/bin/claude")"
expect_line "$(row npm @anthropic-ai/claude-code 2.1.20 "$home/.nvm/versions/node/20" "$home/.nvm/versions/node/20/bin/claude")"
expect_line "$(row npm @anthropic-ai/claude-code 2.1.21 "$home/.asdf/installs/nodejs/20" "$home/.asdf/installs/nodejs/20/bin/claude")"
expect_line "$(row pipx claude-code '?' - "$root/pipx/bin/claude")"
expect_line "$(row uv claude-code '?' - "$root/uv/bin/claude")"
expect_line "$(row cargo claude-code 0.3.0 - "$home/.cargo/bin/claude")"
expect_line "$(row dpkg claude-code '?' - "$root/apt/bin/claude")"
expect_line "$(row file claude '?' - "$home/go/bin/claude")"
expect_line "$(row file claude '?' - "$home/bin/claude")"
[[ "$(grep -c . <<<"$detected")" -eq 19 ]] && v=ok || v=bad
check "nothing else is reported: not the mise versions, not the shims" "$v"

root="$scratch/yes"
plant "$root"
out="$(drive "$root" mac yes)"
v=ok
for gone in "$root/home/.local/share/mise/installs/node/22/bin/claude" "$root/hb/bin/claude" \
  "$root/home/.npm-global/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" \
  "$root/home/.local/share/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8" \
  "$root/home/.nvm/versions/node/20/bin/claude" "$root/home/.asdf/installs/nodejs/20/bin/claude" \
  "$root/cellar/bin/claude" "$root/cellar/Cellar/claude-code" "$root/pipx/bin/claude" "$root/uv/bin/claude" \
  "$root/home/.cargo/bin/claude" "$root/home/go/bin/claude"; do
  exists "$gone" && v=bad
done
exists "$root/home/go/bin/claude.stale" || v=bad
[[ "$(count '^asked:' "$out")" -eq 1 && "$out" == *"asked:  Prune them with"* ]] || v=bad
check "with no prompt every copy of the tool's own package and every writable loose file is removed, and old mise versions are pruned" "$v"
v=ok
for kept in "$root/desk/bin/claude" "$root/home/Library/pnpm/claude" \
  "$root/home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary/claude" \
  "$root/home/.local/share/mise/installs/claude-code/9.9.9/claude" \
  "$root/other/.local/share/mise/installs/claude-code/2.1.1/claude" \
  "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/bin/claude" \
  "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/lib/node_modules/@anthropic-ai/claude-code/package.json" \
  "$root/apt/bin/claude" "$root/home/bin/claude"; do
  exists "$kept" || v=bad
done
check "unknown copies, other packages' copies, root-only copies and the current mise copy are never removed" "$v"
[[ "$(count '^failed:' "$out")" -eq 7 && "$(count '^failed:.*its owner is unknown. Remove it by hand.$' "$out")" -eq 4 &&
   "$out" == *"failed:$root/desk/bin/claude shadows the mise copy of claude-code, and belongs to cask package claude, not to claude-code. Remove one of the two by hand."* &&
   "$out" == *"failed:$root/apt/bin/claude (dpkg claude-code ?) still shadows the mise copy of claude-code. Remove it with: sudo apt-get remove claude-code"* &&
   "$out" == *"failed:$root/home/bin/claude (file claude ?) still shadows the mise copy of claude-code. Remove it with: sudo mv -f $root/home/bin/claude $root/home/bin/claude.stale"* &&
   "$out" == *later:ran* && "$out" == *report:1* ]] && ! exists "$root/sudo.log" && v=ok || v=bad
check "the seven copies it cannot remove are failed steps, sudo commands are printed and never run, the report fails" "$v"
classified="$(
  source "$REPO_DIR/lib/stale.sh"
  for real in "$scratch/x/.local/share/mise/installs/npm-astryxdesign-cli/0.7.19/lib/node_modules/@astryxdesign/cli/clients/cli/bin/astryx.mjs" \
    "$scratch/x/data/installs/npm-astryxdesign-cli/0.7.19/lib/node_modules/@astryxdesign/cli/bin/astryx" \
    "$scratch/x/.local/share/mise/installs/node/22/lib/node_modules/@astryxdesign/cli/bin/astryx" \
    "$scratch/x/brew/Cellar/astryx/0.7.19/libexec/lib/node_modules/@astryxdesign/cli/bin/astryx"; do
    stale_classify npm:@astryxdesign/cli "$real" "$real"
  done
)"
[[ "$(cut -f1-2 <<<"$classified" | tr '\t\n' ': ')" == "unknown:- unknown:- npm:@astryxdesign/cli formula:astryx " ]] && v=ok || v=bad
check "an npm: tool's install in any mise data dir is unknown, under a mise node it is npm, inside a Homebrew keg it is the formula" "$v"
grep -qxF "$root/hb/bin/npm uninstall -g @anthropic-ai/claude-code" "$root/npm.log" &&
  grep -qxF "$root/tools/npm uninstall -g --prefix $root/home/.npm-global @anthropic-ai/claude-code" "$root/npm.log" && v=ok || v=bad
check "each npm copy is removed by its own prefix's npm, or by --prefix when it has none" "$v"
grep -qxF "brew uninstall --formula claude-code" "$root/brew.log" && grep -qxF "brew uninstall --cask claude-code" "$root/brew.log" &&
  ! grep -q unlink "$root/brew.log" && grep -qxF "pipx uninstall claude-code" "$root/tools.log" &&
  grep -qxF "uv tool uninstall claude-code" "$root/tools.log" && grep -qxF "cargo uninstall claude-code" "$root/tools.log" && v=ok || v=bad
check "a formula, a cask, pipx, uv and cargo copy are each removed by their own package manager, with no unlink needed" "$v"

root="$scratch/dependents"
plant "$root"
out="$(STUB_BREW_DEPENDENTS=1 drive "$root" mac yes)"
grep -qxF "brew uninstall --formula claude-code" "$root/brew.log" && grep -qxF "brew unlink claude-code" "$root/brew.log" &&
  ! exists "$root/cellar/bin/claude" && exists "$root/cellar/Cellar/claude-code" &&
  [[ "$out" != *"failed:$root/cellar"* ]] && v=ok || v=bad
check "a formula whose uninstall is refused is unlinked, its keg kept, and nothing fails for it" "$v"

root="$scratch/noop"
plant "$root"
out="$(STUB_NPM_NOOP=1 STUB_BREW_NOOP=1 drive "$root" mac yes)"
[[ "$out" == *"failed:$root/hb/bin/claude (npm @anthropic-ai/claude-code 2.1.241) still shadows the mise copy of claude-code. Remove it with: $root/hb/bin/npm uninstall -g @anthropic-ai/claude-code"* &&
   "$out" == *"failed:$root/cellar/bin/claude (formula claude-code 2.0.5) still shadows the mise copy of claude-code. Remove it with: $root/cellar/bin/brew uninstall --formula claude-code"* &&
   "$out" == *report:1* ]] && grep -qxF "brew unlink claude-code" "$root/brew.log" && exists "$root/hb/bin/claude" && v=ok || v=bad
check "a remover that leaves the copy, and a formula that survives uninstall and unlink, are failed steps with their command" "$v"

root="$scratch/broken"
plant "$root"
exe "$root/home/.local/share/mise/shims/claude" "exit 1"
out="$(drive "$root" mac yes)"
v=ok
for kept in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" "$root/cellar/bin/claude" \
  "$root/home/go/bin/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$kept" || v=bad
done
[[ "$out" != *asked:* && "$out" != *failed:* && "$out" == *"warn:The mise copy of claude-code does not run"* &&
   "$out" == *"left:$root/hb/bin/claude (@anthropic-ai/claude-code 2.1.241) kept: the mise copy of claude-code does not run"* &&
   "$out" == *report:0* ]] || v=bad
check "when the mise copy does not run nothing is removed, it is warned about at once, and listed" "$v"

root="$scratch/pi"
plant "$root"
out="$(drive "$root" pi yes)"
v=ok
for kept in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" "$root/cellar/bin/claude" \
  "$root/home/go/bin/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$kept" || v=bad
done
[[ "$out" != *asked:* && "$out" != *left:* && "$out" != *failed:* && "$out" == *"warn:Not removing $root/hb/bin/claude"* &&
   "$out" == *report:0* ]] || v=bad
check "on the Pi nothing is removed, the copies are named, nothing is listed or failed, and the report passes" "$v"

root="$scratch/noshadow"
plant "$root"
data="$root/home/.local/share/mise"
out="$("$BASH" "$scratch/drive.sh" "$root" mac no "$data/installs/claude-code/9.9.8" "$data/shims" "$data/installs/claude-code/9.9.9")"
exists "$data/installs/claude-code/9.9.8" &&
  [[ "$out" == *"left:old mise versions of claude-code (9.9.8) kept. Remove them with: mise prune --yes --tools claude-code"* &&
     "$out" != *failed:* && "$out" == *report:0* ]] && v=ok || v=bad
check "with no other copy, a declined prune is listed with its command, and the report passes" "$v"

for machine in mac pi; do
  root="$scratch/nomise-$machine"
  plant "$root"
  out="$(STUB_NO_MISE=1 "$BASH" "$scratch/drive.sh" "$root" "$machine" yes "$root/hb/bin" "$root/brew/bin")"
  exists "$root/hb/bin/claude" && exists "$root/brew/bin/claude" &&
    [[ "$out" != *asked:* && "$out" == *"warn:claude-code has no mise copy, so other installs of it were not checked."* &&
       "$out" == *"left:claude-code has no mise copy, so other installs of it were not checked"* && "$out" == *report:0* ]] && v=ok || v=bad
  check "with no mise copy on the $machine nothing is checked or removed, and that is listed" "$v"
done

for fault in classify bins garbage; do
  root="$scratch/fault-$fault"
  plant "$root"
  out="$(FAULT="$fault" drive "$root" mac yes)"
  exists "$root/hb/bin/claude" && exists "$root/cellar/bin/claude" && exists "$root/home/go/bin/claude" &&
    [[ "$out" == *"failed:Checking other installs of claude-code stopped before it finished (exit "*"). Retry with: retry-here"* &&
       "$out" == *"stopped before it finished."* && "$out" == *"left:gh has no mise copy"* &&
       "$out" == *later:ran* && "$out" == *report:1* ]] && v=ok || v=bad
  check "a scan that stops ($fault) is a failed step, nothing is removed, the next tool and the later steps still run" "$v"
done

root="$scratch/pipx-fails"
plant "$root"
out="$(STUB_PIPX_FAIL=1 drive "$root" mac yes)"
exists "$root/pipx/bin/claude" &&
  [[ "$out" == *"failed:$root/pipx/bin/claude (pipx claude-code ?) still shadows the mise copy of claude-code. Remove it with: pipx uninstall claude-code"* &&
     "$out" == *later:ran* ]] && v=ok || v=bad
check "a remover that exits 1 leaves a failed step with its command, and the later steps still run" "$v"

root="$scratch/hang"
plant "$root"
started="$SECONDS"
out="$(STUB_BREW_HANG=1 STALE_STEP_BUDGET=2 drive "$root" mac yes)"
took=$((SECONDS - started))
[[ "$took" -lt 20 && "$out" == *later:ran* && "$out" == *report:1* && "$out" == *"warn:Out of time for removals"* &&
   "$out" == *"failed:$root/cellar/bin/claude (formula claude-code 2.0.5) still shadows the mise copy of claude-code. Remove it with: $root/cellar/bin/brew uninstall --formula claude-code"* ]] && v=ok || v=bad
check "a remover that hangs is killed when the removal budget runs out (${took}s), and what is left fails with its command" "$v"

printf '[tools]\nclaude-code = "latest"\n' >"$scratch/step.toml"

root="$scratch/other-home"
plant "$root"
out="$(STEP_TOOLS="$scratch/step.toml" drive "$root" mac yes)"
v=ok
for kept in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/cellar/bin/claude" "$root/pipx/bin/claude" \
  "$root/home/go/bin/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$kept" || v=bad
done
for log in search npm brew tools; do
  exists "$root/$log.log" && v=bad
done
skipped="not this account's home folder, so other installs of the mise tools were not checked"
[[ "$(count '^warn:' "$out")" -eq 1 && "$out" == *"warn:HOME is $root/home, $skipped."* && "$(count '^left:' "$out")" -eq 1 &&
   "$out" == *"left:HOME is $skipped"* && "$out" != *asked:* && "$out" != *failed:* && "$out" == *later:ran* &&
   "$out" == *report:0* ]] || v=bad
check "with a HOME that is not the account's, nothing is searched, removed or pruned, it is warned about and listed once, and the report passes" "$v"

root="$scratch/account-home"
plant "$root"
ln -s "$root/home" "$root/account"
out="$(STEP_TOOLS="$scratch/step.toml" ACCOUNT_HOME="$root/account" drive "$root" mac yes)"
v=ok
for gone in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/cellar/bin/claude" "$root/pipx/bin/claude" \
  "$root/home/go/bin/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$gone" && v=bad
done
exists "$root/search.log" && [[ "$out" != *"HOME is"* && "$out" == *later:ran* ]] || v=bad
check "with the account's own HOME, reached through a symlink, the same step searches, removes and prunes" "$v"

account="$(python3 -c 'import os, pwd; print(pwd.getpwuid(os.getuid()).pw_dir)')"
shells=("$BASH")
[[ /bin/bash -ef "$BASH" ]] || shells+=(/bin/bash)
for shell in "${shells[@]}"; do
  version="$("$shell" -c 'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"')"
  found="$(HOME="$scratch" "$shell" -c 'set -euo pipefail; source "$1"; stale_account_home' - "$REPO_DIR/lib/stale.sh" 2>&1)" || true
  [[ -n "$account" && "$found" == "$account" ]] && v=ok || v=bad
  check "bash $version: the account's home folder is found whatever HOME is" "$v"
done

install_fn="$(sed -n '/^install_mise_tools() {$/,/^}$/p' "$REPO_DIR/install.sh")"
main_fn="$(sed -n '/^main() {$/,/^}$/p' "$REPO_DIR/install.sh")"
after_prompt="$(sed -n '/Skipped. Run later with: mise upgrade/,$p' <<<"$main_fn")"
[[ "$install_fn" != *check_stale_installs* && "$after_prompt" == *'check_stale_installs "$machine" "$stale_retry" "${mise_srcs[@]}"'* ]] && v=ok || v=bad
check "install.sh checks for stale copies after the mise prompt, whatever the answer" "$v"

printf '[tools]\nclaude-code = "latest"\n"npm:x" = "latest"\nnode = "22"\n' >"$scratch/skip.toml"
printf 'min_version = "2026.1.1"\n[tools]\njq = "latest"\n' >"$scratch/extra.toml"
{
  cat <<'STUBS'
set -euo pipefail
error() { echo "error:$*"; }
STALE_LEFT=()
INSTALL_FAILED=()
STALE_STEP_BUDGET=180
STUBS
  echo "source '$REPO_DIR/lib/stale.sh'"
  cat <<'STUBS'
stale_search_dirs() { echo /nowhere; }
stale_account_home() { echo "$HOME"; }
remove_stale_copies() { echo "checked:$2"; }
STUBS
  for fn in fail_step run_contained_save run_contained mise_config_tools check_stale_installs; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
check_stale_installs mac retry-here "$@"
echo reached
DRIVE
} >"$scratch/skip.sh"
out="$("$BASH" "$scratch/skip.sh" "$scratch/skip.toml")" || true
[[ "$out" == $'checked:claude-code\nchecked:npm:x\nreached' ]] && v=ok || v=bad
check "the stale check skips node, checks every other tool, and survives node as the last tool" "$v"
out="$("$BASH" "$scratch/skip.sh" "$scratch/skip.toml" "$scratch/extra.toml")" || true
[[ "$out" == $'checked:claude-code\nchecked:npm:x\nchecked:jq\nreached' ]] && v=ok || v=bad
check "the stale check covers the profile's own tools too, and reads no key above [tools] as a tool" "$v"

exit "$FAIL"
