#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

rules() {
  cat <<'RULES'
check-stale-installs drives lib/stale.sh and the stale-install step of
install.sh against planted fake installs in a scratch tree, with stubbed mise,
npm and brew, and asserts:

  1. every directory searched and every path or prefix found is inside the
     scratch tree, checked before every scenario that can remove anything
  2. npm globals of the tool under a Homebrew-like prefix, a mise-node prefix
     and an npm-global prefix with no npm of its own, the claude-code cask and
     Claude's native installer are found, with their versions
  3. the desktop claude cask, a VS Code bundle, a pnpm copy and any other mise
     data dir's install of the tool, with or without a "mise" path segment,
     are reported as unknown, warned about at once, and never removed; npm
     globals under a mise, nvm or asdf node stay removable
  4. the tool's own mise versions, old or current, and mise's shims are not
     reported
  5. with consent, every known copy is removed and old mise versions pruned
  6. a remover that exits 0 but leaves the copy is reported as failed, and
     the end-of-run report fails
  7. when the mise copy does not run, nothing is removed or pruned, and that
     is warned about at once
  8. on the Pi, with a mise copy, nothing is removed or pruned and nothing is
     reported as left
  9. a declined removal is listed with its command, and the report passes
 10. a tool with no mise copy is warned about and listed as not checked, on
     the Pi too, nothing is removed, and the report passes
 11. install.sh runs the check outside the install-and-upgrade prompt, so a
     declined prompt still detects stale copies
 12. the check skips node, which the npm: tools need, so a Homebrew node is
     never reported; every other tool is still checked, and a config whose
     last tool is node does not abort the step under `set -e`
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-stale-installs.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(realpath "$(mktemp -d)")"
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

  exe "$root/brew/Caskroom/claude-code/2.1.200/claude" "echo 2.1.200"
  mkdir -p "$root/brew/bin"
  ln -s ../Caskroom/claude-code/2.1.200/claude "$root/brew/bin/claude"
  exe "$root/desk/Caskroom/claude/1.0/claude" "echo desktop"
  mkdir -p "$root/desk/bin"
  ln -s ../Caskroom/claude/1.0/claude "$root/desk/bin/claude"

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
    "$home/.nvm/versions/node/20/bin" "$home/.asdf/installs/nodejs/20/bin"
}

{
  cat <<'STUBS'
set -euo pipefail
root="$1" machine="$2" answer="$3"
shift 3
export HOME="$root/home"
export PATH="$root/tools:/usr/bin:/bin"
stub_data="$HOME/.local/share/mise"
info() { :; }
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
    "ls --prunable") if [[ -d "$stub_data/installs/claude-code/9.9.8" ]]; then echo "claude-code  9.9.8"; fi ;;
    "prune --yes") rm -rf "$stub_data/installs/claude-code/9.9.8" ;;
  esac
  return 0
}
brew() {
  if [[ "$*" == "uninstall --cask claude-code" ]]; then
    rm -rf "$root/brew/bin/claude" "$root/brew/Caskroom/claude-code"
  fi
}
STUBS
  echo "source '$REPO_DIR/lib/stale.sh'"
  sed -n '/^SKIP_LIST=($/,/^)$/p' "$REPO_DIR/install.sh"
  for fn in shell_command fail_step should_skip run_with_timeout mise_copy_runs remove_stale_copies report_run; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
STALE_LEFT=()
INSTALL_FAILED=()
if [[ "$machine" == detect ]]; then
  stale_copies claude-code "$@"
  exit 0
fi
remove_stale_copies "$machine" claude-code "$@"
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
  done < <(bash "$scratch/drive.sh" "$root" detect - "${dirs[@]}")
  bash "$scratch/drive.sh" "$root" "$@" "${dirs[@]}"
}

exists() { [[ -e "$1" || -L "$1" ]]; }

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
expect_line "npm"$'\t'"@anthropic-ai/claude-code"$'\t'"2.1.100"$'\t'"$data/installs/node/22"$'\t'"$data/installs/node/22/bin/claude"
expect_line "npm"$'\t'"@anthropic-ai/claude-code"$'\t'"2.1.241"$'\t'"$root/hb"$'\t'"$root/hb/bin/claude"
expect_line "npm"$'\t'"@anthropic-ai/claude-code"$'\t'"2.1.150"$'\t'"$home/.npm-global"$'\t'"$home/.npm-global/bin/claude"
expect_line "cask"$'\t'"claude-code"$'\t'"2.1.200"$'\t'"$root/brew"$'\t'"$root/brew/bin/claude"
expect_line "native"$'\t'"claude"$'\t'"2.0.0"$'\t'"$home/.local/share/claude"$'\t'"$home/.local/bin/claude"
expect_line "unknown"$'\t'"-"$'\t'"?"$'\t'"-"$'\t'"$root/desk/bin/claude"
expect_line "unknown"$'\t'"-"$'\t'"?"$'\t'"-"$'\t'"$home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary/claude"
expect_line "unknown"$'\t'"-"$'\t'"?"$'\t'"-"$'\t'"$home/Library/pnpm/claude"
expect_line "unknown"$'\t'"-"$'\t'"?"$'\t'"-"$'\t'"$root/other/.local/share/mise/installs/claude-code/2.1.1/claude"
expect_line "unknown"$'\t'"-"$'\t'"?"$'\t'"-"$'\t'"$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/bin/claude"
expect_line "npm"$'\t'"@anthropic-ai/claude-code"$'\t'"2.1.20"$'\t'"$home/.nvm/versions/node/20"$'\t'"$home/.nvm/versions/node/20/bin/claude"
expect_line "npm"$'\t'"@anthropic-ai/claude-code"$'\t'"2.1.21"$'\t'"$home/.asdf/installs/nodejs/20"$'\t'"$home/.asdf/installs/nodejs/20/bin/claude"
[[ "$(grep -c . <<<"$detected")" -eq 12 ]] && v=ok || v=bad
check "nothing else is reported: not the mise versions, not the shims" "$v"

root="$scratch/yes"
plant "$root"
out="$(drive "$root" mac yes)"
v=ok
for gone in "$root/home/.local/share/mise/installs/node/22/bin/claude" "$root/hb/bin/claude" \
  "$root/home/.npm-global/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" \
  "$root/home/.local/share/claude" "$root/home/.local/share/mise/installs/claude-code/9.9.8" \
  "$root/home/.nvm/versions/node/20/bin/claude" "$root/home/.asdf/installs/nodejs/20/bin/claude"; do
  exists "$gone" && v=bad
done
check "with consent every known copy is removed and old mise versions are pruned" "$v"
v=ok
for kept in "$root/desk/bin/claude" "$root/home/Library/pnpm/claude" \
  "$root/home/.vscode/extensions/anthropic.claude-code-1/resources/native-binary/claude" \
  "$root/home/.local/share/mise/installs/claude-code/9.9.9/claude" \
  "$root/other/.local/share/mise/installs/claude-code/2.1.1/claude" \
  "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/bin/claude" \
  "$root/elsewhere/installs/npm-anthropic-ai-claude-code/1.2.3/lib/node_modules/@anthropic-ai/claude-code/package.json"; do
  exists "$kept" || v=bad
done
check "unknown copies, other mise data dirs' installs and the current mise copy are never removed" "$v"
[[ "$(grep -c '^left:.*owner is unknown' <<<"$out")" -eq 5 && "$(grep -c '^warn:.*owner is unknown' <<<"$out")" -eq 5 &&
   "$out" != *failed:* && "$out" == *report:0* ]] && v=ok || v=bad
check "the five unknown copies are warned about at once and listed, nothing failed, the report passes" "$v"

classified="$(
  source "$REPO_DIR/lib/stale.sh"
  stale_classify npm:@astryxdesign/cli "$scratch/x/.local/share/mise/installs/npm-astryxdesign-cli/0.7.19/lib/node_modules/@astryxdesign/cli/clients/cli/bin/astryx.mjs"
  stale_classify npm:@astryxdesign/cli "$scratch/x/data/installs/npm-astryxdesign-cli/0.7.19/lib/node_modules/@astryxdesign/cli/bin/astryx"
  stale_classify npm:@astryxdesign/cli "$scratch/x/.local/share/mise/installs/node/22/lib/node_modules/@astryxdesign/cli/bin/astryx"
)"
[[ "$(cut -f1 <<<"$classified" | tr '\n' ' ')" == "unknown unknown npm " ]] && v=ok || v=bad
check "an npm: tool's install in any mise data dir is unknown, under a mise node it is npm" "$v"
grep -qxF "$root/hb/bin/npm uninstall -g @anthropic-ai/claude-code" "$root/npm.log" &&
  grep -qxF "$root/tools/npm uninstall -g --prefix $root/home/.npm-global @anthropic-ai/claude-code" "$root/npm.log" && v=ok || v=bad
check "each npm copy is removed by its own prefix's npm, or by --prefix when it has none" "$v"

root="$scratch/noop"
plant "$root"
out="$(STUB_NPM_NOOP=1 drive "$root" mac yes)"
[[ "$out" == *"failed:$root/hb/bin/claude"* && "$out" == *report:1* ]] && exists "$root/hb/bin/claude" && v=ok || v=bad
check "a remover that leaves the copy is reported as failed and the report fails" "$v"

root="$scratch/broken"
plant "$root"
exe "$root/home/.local/share/mise/shims/claude" "exit 1"
out="$(drive "$root" mac yes)"
v=ok
for kept in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" \
  "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$kept" || v=bad
done
[[ "$out" != *asked:* && "$out" == *"warn:The mise copy of claude-code does not run"* &&
   "$out" == *"left:$root/hb/bin/claude (@anthropic-ai/claude-code 2.1.241) kept: the mise copy of claude-code does not run"* &&
   "$out" == *report:0* ]] || v=bad
check "when the mise copy does not run nothing is removed, it is warned about at once, and listed" "$v"

root="$scratch/pi"
plant "$root"
out="$(drive "$root" pi yes)"
v=ok
for kept in "$root/hb/bin/claude" "$root/brew/bin/claude" "$root/home/.local/bin/claude" \
  "$root/home/.local/share/mise/installs/claude-code/9.9.8"; do
  exists "$kept" || v=bad
done
[[ "$out" != *asked:* && "$out" != *left:* && "$out" == *"warn:Not removing $root/hb/bin/claude"* && "$out" == *report:0* ]] || v=bad
check "on the Pi nothing is removed, the copies are named, and the report passes" "$v"

root="$scratch/declined"
plant "$root"
out="$(drive "$root" mac no)"
exists "$root/hb/bin/claude" && exists "$root/home/.local/share/mise/installs/claude-code/9.9.8" &&
  [[ "$out" == *"left:$root/hb/bin/claude (@anthropic-ai/claude-code 2.1.241) kept. Remove it with: $root/hb/bin/npm uninstall -g @anthropic-ai/claude-code"* &&
     "$out" == *"left:old mise versions of claude-code (9.9.8) kept"* && "$out" == *report:0* ]] && v=ok || v=bad
check "a declined removal is listed with its command, and the report passes" "$v"

for machine in mac pi; do
  root="$scratch/nomise-$machine"
  plant "$root"
  out="$(STUB_NO_MISE=1 bash "$scratch/drive.sh" "$root" "$machine" yes "$root/hb/bin" "$root/brew/bin")"
  exists "$root/hb/bin/claude" && exists "$root/brew/bin/claude" &&
    [[ "$out" != *asked:* && "$out" == *"warn:claude-code has no mise copy, so other installs of it were not checked."* &&
       "$out" == *"left:claude-code has no mise copy, so other installs of it were not checked"* && "$out" == *report:0* ]] && v=ok || v=bad
  check "with no mise copy on the $machine nothing is checked or removed, and that is listed" "$v"
done

install_fn="$(sed -n '/^install_mise_tools() {$/,/^}$/p' "$REPO_DIR/install.sh")"
main_fn="$(sed -n '/^main() {$/,/^}$/p' "$REPO_DIR/install.sh")"
after_prompt="$(sed -n '/Skipped. Run later with: mise upgrade/,$p' <<<"$main_fn")"
[[ "$install_fn" != *check_stale_installs* && "$after_prompt" == *'check_stale_installs "$mise_src" "$machine"'* ]] && v=ok || v=bad
check "install.sh checks for stale copies after the mise prompt, whatever the answer" "$v"

printf '[tools]\nclaude-code = "latest"\n"npm:x" = "latest"\nnode = "22"\n' >"$scratch/skip.toml"
{
  cat <<'STUBS'
set -euo pipefail
stale_search_dirs() { echo /nowhere; }
remove_stale_copies() { echo "checked:$2"; }
STUBS
  for fn in mise_config_tools check_stale_installs; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
check_stale_installs "$1" mac
echo reached
DRIVE
} >"$scratch/skip.sh"
out="$(bash "$scratch/skip.sh" "$scratch/skip.toml")" || true
[[ "$out" == $'checked:claude-code\nchecked:npm:x\nreached' ]] && v=ok || v=bad
check "the stale check skips node, checks every other tool, and survives node as the last tool" "$v"

exit "$FAIL"
