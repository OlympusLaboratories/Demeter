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
  4. with and without --yes, mise trusts this checkout by its physical path and
     looks for no config above it, and git never asks for a login; MISE_YES is
     never set, because it trusts whatever mise reads and records that for good
  5. under --yes a tool build reads nothing from the caller's stdin, and git and
     sudo get an askpass program that fails, even when the caller has working
     ones; without --yes the caller's stdin and askpass programs are kept
  6. on a terminal, mise install, mise upgrade and the tool build get no
     terminal for their output, because mise asks only when it has one
  7. with the real mise, when it is installed, a build runs in an untrusted
     checkout inside a home folder that has an untrusted config, while a tool of
     the user's own config is missing; the home folder's config is not applied,
     and no trust is recorded, even with MISE_CONFIG_DIR moved
  8. main moves into the repo and then turns the questions off, both before its
     first ask, because mise reads the config of the folder it starts in
  9. a relative path override still means the caller's folder after that move
  10. install-tools.sh gives sudo -A and DEBIAN_FRONTEND only under --yes; an
     inherited SUDO_ASKPASS alone leaves the command a plain sudo apt-get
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

report() {
  if [[ "$2" == "$3" ]]; then
    echo "  ok   — $1"
  else
    printf '  FAIL — %s\n         want: %s\n         got:  %s\n' "$1" "$2" "$3"
    FAIL=1
  fi
}

mkdir -p "$scratch/bin" "$scratch/caller" "$scratch/outer/repo/tool"
ln -s "$scratch/outer" "$scratch/link"
repo="$scratch/link/repo"
checkout="$(cd "$repo" && pwd -P)"
printf '[env]\nFROM_OUTER = "applied"\n' >"$scratch/outer/.mise.toml"
printf '[env]\nFROM_TOOL = "applied"\n' >"$repo/tool/.mise.toml"
printf 'install:\n\t@echo "outer=$(FROM_OUTER) tool=$(FROM_TOOL)"\n' >"$repo/tool/Makefile"

cat >"$scratch/bin/mise" <<'MISE'
#!/usr/bin/env bash
read -r line || line=nothing
askpass() { "$1" 2>/dev/null || echo fails; }
if [[ -t 1 || -t 2 ]]; then echo "$1 can ask"; else echo "$1 cannot ask"; fi
echo "yes=${MISE_YES:-} trusted=${MISE_TRUSTED_CONFIG_PATHS:-} ceiling=${MISE_CEILING_PATHS:-} git=${GIT_TERMINAL_PROMPT:-}"
echo "stdin=$line git-askpass=$(askpass "${GIT_ASKPASS:-}") sudo-askpass=$(askpass "${SUDO_ASKPASS:-}")"
MISE
printf '#!/usr/bin/env bash\necho "sudo $*"\n' >"$scratch/bin/sudo"
printf '#!/usr/bin/env bash\necho caller-git\n' >"$scratch/bin/git-helper"
printf '#!/usr/bin/env bash\necho caller-sudo\n' >"$scratch/bin/sudo-helper"
chmod +x "$scratch/bin"/*

{
  cat <<'STUBS'
set -euo pipefail
ASSUME_YES="$1"
REPO_DIR="$2"
editor_cli() { echo code; }
info() { :; }
fail_step() { echo "failed: $*"; }
STUBS
  for fn in enter_repo prevent_tool_prompts run_tool_install mise_config_tools install_mise_tools; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  sed -n '/^apt_get() {$/,/^}$/p' "$REPO_DIR/shell/install-tools.sh"
  echo 'eval "$3"'
} >"$scratch/drive-prompts.sh"

drive() {
  local assume_yes="$1" steps="$2"
  shift 2
  ( cd "$scratch/caller" && printf 'answer\n' |
    env -u MISE_YES -u MISE_TRUSTED_CONFIG_PATHS -u MISE_CEILING_PATHS -u GIT_TERMINAL_PROMPT -u DEMETER_ASSUME_YES -u CI \
      GIT_ASKPASS="$scratch/bin/git-helper" SUDO_ASKPASS="$scratch/bin/sudo-helper" "$@" \
      bash "$scratch/drive-prompts.sh" "$assume_yes" "$repo" "$steps" 2>&1 ) || true
}

stubbed="PATH=$scratch/bin:$PATH"
mise_env="trusted=$checkout ceiling=${checkout%/*} git=0"
build='prevent_tool_prompts; run_tool_install "$REPO_DIR/tool"'

report "under --yes a tool build cannot ask anything" \
  "exec cannot ask
yes= $mise_env
stdin=nothing git-askpass=fails sudo-askpass=fails" "$(drive true "$build" "$stubbed")"
report "without --yes a tool build keeps the caller's stdin and askpass programs" \
  "exec cannot ask
yes= $mise_env
stdin=answer git-askpass=caller-git sudo-askpass=caller-sudo" "$(drive false "$build" "$stubbed")"

on_terminal="$(cd "$scratch/caller" && printf 'answer\n%.0s' 1 2 3 4 | env "$stubbed" python3 -c '
import pty, signal, sys
signal.alarm(60)
pty.spawn(sys.argv[1:])
' bash "$scratch/drive-prompts.sh" false "$repo" "$build; install_mise_tools '$scratch/config.toml'" 2>&1 | tr -d '\r' | grep ' ask$' || true)"
report "on a terminal mise gets no terminal to ask on" \
  "exec cannot ask
install cannot ask
upgrade cannot ask
  ls cannot ask" "$on_terminal"

if real_mise="$(type -P mise)"; then
  home="$scratch/outer"
  plugin="$scratch/data/plugins/planted"
  mkdir -p "$home/.config/mise" "$scratch/moved" "$plugin/bin"
  printf '[tools]\nplanted = "1"\n' | tee "$home/.config/mise/config.toml" >"$scratch/moved/config.toml"
  printf '#!/usr/bin/env bash\necho 1\n' >"$plugin/bin/list-all"
  printf '#!/usr/bin/env bash\nmkdir -p "$ASDF_INSTALL_PATH/bin"\n' >"$plugin/bin/install"
  chmod +x "$plugin/bin"/*
  for config_dir in "$home/.config/mise" "$scratch/moved"; do
    for assume_yes in true false; do
      state="$(mktemp -d "$scratch/state.XXXXXX")"
      label="--yes: $assume_yes, config in ${config_dir##*/}"
      cp -R "$scratch/data" "$state/data"
      out="$(drive "$assume_yes" "$build" HOME="$home" PATH="${real_mise%/*}:$PATH" MISE_CONFIG_DIR="$config_dir" \
        MISE_STATE_DIR="$state/state" MISE_DATA_DIR="$state/data" MISE_CACHE_DIR="$state/cache")"
      report "the real mise builds and ignores the home folder's config ($label)" \
        "outer= tool=applied" "$(grep '^outer=' <<<"$out" || echo "$out")"
      report "the real mise installed the missing tool of the user's config ($label)" \
        "$state/data/installs/planted/1" "$(ls -d "$state/data/installs/planted/1" 2>&1)"
      report "the real mise records no trust ($label)" \
        "" "$(ls "$state/state/trusted-configs" 2>/dev/null || true)"
    done
  done
else
  echo "  skip — mise is not installed, so only the stub was driven"
fi

order="$(sed -n '/^main() {$/,/^}$/p' "$REPO_DIR/install.sh" |
  grep -oE 'enter_repo$|prevent_tool_prompts$|ask "' | head -3 | paste -sd ' ' -)"
report "main turns the questions off inside the repo before its first ask" \
  'enter_repo prevent_tool_prompts ask "' "$order"

show='enter_repo; echo "$DEMETER_ZSH_PLUGINS $PEACOCK_SCAN_ROOT $(pwd -P)"'
caller="$(cd "$scratch/caller" && pwd)"
report "a relative path override keeps the caller's folder" \
  "$caller/plugins $caller/scan $checkout" \
  "$(drive true "$show" DEMETER_ZSH_PLUGINS=plugins PEACOCK_SCAN_ROOT=scan)"
report "an absolute path override is unchanged, and an empty one stays empty" \
  "/plugins  $checkout" "$(drive true "$show" DEMETER_ZSH_PLUGINS=/plugins PEACOCK_SCAN_ROOT=)"

apt='prevent_tool_prompts; apt_get update'
report "under --yes sudo uses the failing askpass program" \
  "sudo -A DEBIAN_FRONTEND=noninteractive apt-get update" "$(drive true "$apt" "$stubbed")"
report "without --yes an inherited SUDO_ASKPASS leaves a plain sudo apt-get" \
  "sudo apt-get update" "$(drive false "$apt" "$stubbed")"
report "install-tools.sh reaches apt-get only through apt_get" \
  0 "$(grep -E '^[^"]*sudo ' "$REPO_DIR/shell/install-tools.sh" | grep -cvF 'apt-get "$@"' || true)"

exit "$FAIL"
