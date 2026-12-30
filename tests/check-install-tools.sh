#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAIL=0

check() {
  if [[ "$2" == ok ]]; then
    echo "  ok   — $1"
  else
    echo "  FAIL — $1"
    FAIL=1
  fi
}

rules() {
  cat <<'RULES'
check-install-tools runs the whole of shell/install-tools.sh with every terminal
tool missing, under this bash and /bin/bash. PATH is one scratch folder of stubs,
so no real package manager, download or clone can run. It asserts:

  1. with a HOME that is not the account's home folder, brew never runs, one line
     names the packages that were not installed, the plugins still land under that
     HOME, and the exit status is 0
  2. the same on an apt machine: neither sudo nor apt-get runs, and starship is
     still downloaded into that HOME and no longer counts as missing
  3. with such a HOME, a plugin that cannot be cloned or a download that fails
     still exits 1, although packages were skipped
  4. with the account's own HOME, reached through a symlink, brew install and
     sudo apt-get install run, nothing is skipped, and a tool still missing
     exits 1
  5. an exported CDPATH and a relative path to the script change none of this
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-install-tools.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(mktemp -d)"
scratch="$(cd "$scratch" && pwd -P)"
trap 'rm -rf "$scratch"' EXIT

mkdir -p "$scratch/brew" "$scratch/apt" "$scratch/account/shell" "$scratch/account/lib"

for tool in dirname mkdir tr chmod sh; do
  ln -s "$(type -P "$tool")" "$scratch/brew/$tool"
  ln -s "$(type -P "$tool")" "$scratch/apt/$tool"
done

stub() {
  local path="$1" name="${1##*/}"
  printf '#!/bin/sh\necho "%s $*" >>"$CALLS"\n%s\n' "$name" "$2" >"$path"
  chmod +x "$path"
}
stub "$scratch/brew/brew" 'exit 0'
stub "$scratch/apt/sudo" 'exit 0'
stub "$scratch/apt/apt-get" 'exit 0'
stub "$scratch/apt/fzf" 'exit 0'
for bin in brew apt; do
  stub "$scratch/$bin/curl" '[ -z "${DOWNLOAD_FAILS:-}" ] || exit 1
echo ": >\"\$3/starship\"; chmod +x \"\$3/starship\""'
  stub "$scratch/$bin/git" '[ -z "${CLONE_FAILS:-}" ] || exit 1
for dir; do :; done
mkdir -p "$dir"'
done

cp "$REPO_DIR/shell/install-tools.sh" "$scratch/account/shell/"
cp "$REPO_DIR/lib/stale.sh" "$scratch/account/lib/"
echo 'stale_account_home() { echo "$ACCOUNT_HOME"; }' >>"$scratch/account/lib/stale.sh"

for bin in brew apt; do
  for name in brew sudo apt-get curl git; do
    found="$(PATH="$scratch/$bin" type -P "$name")" || continue
    if [[ "$found" != "$scratch/$bin/$name" ]]; then
      echo "FAIL — refusing: $name resolves to $found, outside the scratch tree" >&2
      exit 1
    fi
  done
done

run() {
  local tree="$1" bin="$2"
  shift 2
  rm -rf "${scratch:?}/home" "$scratch/calls"
  mkdir -p "$scratch/home"
  : >"$scratch/calls"
  status=0
  out="$(cd "$tree" && env -i HOME="$scratch/home" PATH="$scratch/$bin" CALLS="$scratch/calls" "$@" \
    "$shell" shell/install-tools.sh 2>&1)" || status=$?
  calls="$(<"$scratch/calls")"
}

plugins_cloned() {
  local name
  for name in zsh-autosuggestions zsh-syntax-highlighting zsh-completions; do
    [[ -d "$scratch/home/.local/share/zsh/$name" ]] || return 1
  done
}

skipped="HOME is $scratch/home, not this account's home folder, so these packages were not installed:"
ln -s "$scratch/home" "$scratch/account-home"

shells=("$BASH")
[[ /bin/bash -ef "$BASH" ]] || shells+=(/bin/bash)
for shell in "${shells[@]}"; do
  version="$("$shell" -c 'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"')"

  run "$REPO_DIR" brew
  [[ "$status" -eq 0 && "$calls" != *"brew "* && "$(grep -cF "$skipped" <<<"$out")" -eq 1 &&
     "$out" == *"$skipped starship fzf fd bat direnv tmux ripgrep jq"* && "$out" == *"Still missing: starship"* ]] &&
    plugins_cloned && v=ok || v=bad
  check "bash $version: with another HOME, brew never runs, the skip is one line, the plugins are cloned, exit 0" "$v"

  run "$REPO_DIR" apt
  [[ "$status" -eq 0 && "$calls" != *"sudo "* && "$calls" != *"apt-get "* && "$calls" == *"curl "*starship.rs* &&
     "$(grep -cF "$skipped" <<<"$out")" -eq 1 && "$out" == *"$skipped fd-find bat direnv tmux ripgrep jq"* &&
     "$out" == *"Still missing: fd bat direnv tmux rg jq"* ]] &&
    plugins_cloned && v=ok || v=bad
  check "bash $version: with another HOME, neither sudo nor apt-get runs, the skip is one line, starship and the plugins are fetched, exit 0" "$v"

  run "$REPO_DIR" brew CLONE_FAILS=1
  [[ "$status" -eq 1 && "$out" == *"Failed to clone zsh-completions"* ]] && v=ok || v=bad
  check "bash $version: with another HOME, a plugin that cannot be cloned exits 1" "$v"

  run "$REPO_DIR" apt DOWNLOAD_FAILS=1
  [[ "$status" -eq 1 && "$out" == *"$skipped"* && "$out" == *"Still missing: starship fd"* ]] && plugins_cloned && v=ok || v=bad
  check "bash $version: with another HOME, a starship download that fails exits 1, although packages were skipped" "$v"

  run "$scratch/account" brew ACCOUNT_HOME="$scratch/account-home"
  [[ "$status" -eq 1 && "$calls" == *"brew install starship fzf fd bat direnv tmux ripgrep jq"* &&
     "$out" != *"HOME is"* && "$out" == *"Still missing: starship"* ]] && v=ok || v=bad
  check "bash $version: with the account's own HOME, brew install runs, and a tool still missing exits 1" "$v"

  run "$scratch/account" apt ACCOUNT_HOME="$scratch/account-home"
  [[ "$status" -eq 1 && "$calls" == *"sudo apt-get update"* &&
     "$calls" == *"sudo apt-get install -y --no-install-recommends fd-find bat direnv tmux ripgrep jq"* &&
     "$out" != *"HOME is"* ]] && v=ok || v=bad
  check "bash $version: with the account's own HOME, sudo apt-get install runs, and a tool still missing exits 1" "$v"

  run "$scratch/account" brew ACCOUNT_HOME="$scratch/account-home" CDPATH=.
  [[ "$calls" == *"brew install "* && "$out" != *"HOME is"* && "$out" != *"No such file"* ]] && v=ok || v=bad
  check "bash $version: with an exported CDPATH and a relative path, brew install still runs" "$v"
done

exit "$FAIL"
