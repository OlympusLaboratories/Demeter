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
  3. every npm: tool in mise/global.toml or a profile's .mise-tools.toml has
     node declared in one of the two, because mise needs npm to install the
     tool and node to run it, and a machine whose own mise config or Homebrew
     supplies node hides the gap; no tool is in both files, because mise
     2026.4.28 and 2026.12.18 disagree on which of two conf.d files wins; a
     file that parses to no tools fails rather than passing vacuously, and
     each of the three refusals is driven on a planted file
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
  11. the mise step of main links a profile's .mise-tools.toml beside the shared
     file, installs, upgrades and checks the tools of both, links nothing new
     on a second run, and removes the link when the next profile ships no such
     file; the dotfile loop never links that file into the home folder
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

report() {
  if [[ "$2" == "$3" ]]; then
    echo "  ok   — $1"
  else
    printf '  FAIL — %s\n         want: %s\n         got:  %s\n' "$1" "$2" "$3"
    FAIL=1
  fi
}

tools_problem() {
  local file all="" one
  for file in "$@"; do
    one="$(bash "$scratch/parse.sh" "$file")"
    [[ -n "$one" ]] || { echo "no tools parsed"; return 0; }
    all+="$one"$'\n'
  done
  if [[ -n "$(sort <<<"${all%$'\n'}" | uniq -d)" ]]; then
    echo "declared twice: $(sort <<<"${all%$'\n'}" | uniq -d | paste -sd ' ' -)"
  elif grep -q '^npm:' <<<"$all" && ! grep -qx node <<<"$all"; then
    echo "npm: without node"
  fi
}

shared="$REPO_DIR/mise/global.toml"
report "mise/global.toml has node beside its npm: tools and no tool twice" "" "$(tools_problem "$shared")"
names="$(cd "$REPO_DIR/tests" && python3 -c 'import profile_discovery; print("\n".join(profile_discovery.names()))')"
report "the profiles whose own mise tools are checked were found" yes "${names:+yes}"
while IFS= read -r profile; do
  extra="$REPO_DIR/profiles/$profile/.mise-tools.toml"
  [[ -f "$extra" ]] || continue
  report "the mise tools of $profile fit beside mise/global.toml" "" "$(tools_problem "$shared" "$extra")"
done <<<"$names"

printf '[tools]\n"npm:planted" = "latest"\n' >"$scratch/npm.toml"
printf '[tools]\nnode = "20"\n' >"$scratch/node.toml"
printf '[tool]\njq = "latest"\n' >"$scratch/typo.toml"
report "an npm: tool with node in the other file is accepted" "" "$(tools_problem "$scratch/node.toml" "$scratch/npm.toml")"
report "an npm: tool with node in neither file is refused" "npm: without node" "$(tools_problem "$scratch/config.toml" "$scratch/npm.toml")"
report "a tool in both files is refused" "declared twice: node" "$(tools_problem "$shared" "$scratch/node.toml")"
report "a file with no tools is refused" "no tools parsed" "$(tools_problem "$shared" "$scratch/typo.toml")"

planted="$scratch/planted"
mkdir -p "$planted/mise" "$planted/profiles/own" "$planted/profiles/plain" "$planted/home"
cp "$scratch/node.toml" "$planted/mise/global.toml"
cp "$scratch/npm.toml" "$planted/profiles/own/.mise-tools.toml"
touch "$planted/profiles/own/.rc" "$planted/profiles/plain/.rc"
{
  cat <<'STUBS'
set -euo pipefail
REPO_DIR="$1" user_dir="$1/profiles/$2" profile="$2" home="$1/home" machine=mac
info() { :; }
bold() { :; }
warn() { echo "warn:$*"; }
success() { echo "${*//$REPO_DIR\//}"; }
ask() { return 0; }
should_skip() { return 1; }
is_rdev_managed() { return 1; }
fail_step() { echo "failed:$*"; }
mise() { [[ "$1" == ls ]] || echo "mise:$*"; }
run_contained() { shift 2; "$@"; }
check_stale_installs() { shift 2; echo "checked:$(mise_config_tools "$@" | paste -sd ' ' -)"; }
STUBS
  for fn in shell_command link_file mise_config_tools install_mise_tools; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  echo 'steps() {'
  sed -n '/^  for src in "\$user_dir"\/\.\*; do$/,/^  done$/p' "$REPO_DIR/install.sh"
  sed -n '/^  local mise_srcs=/,/^  fi$/p' "$REPO_DIR/install.sh"
  printf '}\nsteps\n'
} >"$scratch/drive-profile.sh"

both="mise:install node npm:planted
mise:upgrade node npm:planted
checked:node npm:planted"
report "a profile's own mise tools are linked, installed and checked with the shared ones" \
  "Linked: home/.rc -> profiles/own/.rc
Linked: home/.config/mise/conf.d/demeter.toml -> mise/global.toml
Linked: home/.config/mise/conf.d/demeter-profile.toml -> profiles/own/.mise-tools.toml
$both" "$(bash "$scratch/drive-profile.sh" "$planted" own 2>&1)"
report "a second run links nothing new" \
  "Already linked: home/.rc
Already linked: home/.config/mise/conf.d/demeter.toml
Already linked: home/.config/mise/conf.d/demeter-profile.toml
$both" "$(bash "$scratch/drive-profile.sh" "$planted" own 2>&1)"
rm "$planted/home/.rc"
report "a profile with no mise tools of its own drops the last profile's link" \
  "Linked: home/.rc -> profiles/plain/.rc
Already linked: home/.config/mise/conf.d/demeter.toml
Removed the mise tool link of another profile: home/.config/mise/conf.d/demeter-profile.toml
mise:install node
mise:upgrade node
checked:node" "$(bash "$scratch/drive-profile.sh" "$planted" plain 2>&1)"
report "only the shared link is left, and the profile file never reached the home folder" \
  "./.config/mise/conf.d/demeter.toml ./.rc" "$(cd "$planted/home" && find . -type l | sort | paste -sd ' ' -)"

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
