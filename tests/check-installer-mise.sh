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
  4. with and without --yes, a tool build gets MISE_YES=1 and
     GIT_TERMINAL_PROMPT=0, so mise never asks whether to trust a config of this
     repo and git never asks for a login
  5. under --yes a tool build reads nothing from the caller's stdin, and git and
     sudo get an askpass program that fails; without --yes the caller's stdin
     and askpass programs are left alone
  6. main moves into the repo and then turns the questions off, both before its
     first ask, because mise reads the config of the folder it starts in
  7. install-tools.sh passes -A to sudo only when SUDO_ASKPASS is set, because
     sudo reads the terminal even when stdin is closed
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

mkdir -p "$scratch/bin" "$scratch/tool"
touch "$scratch/tool/.mise.toml"

cat >"$scratch/bin/mise" <<'MISE'
#!/usr/bin/env bash
read -r line || line=nothing
askpass() {
  [[ -n "$1" ]] || { echo unset; return; }
  "$1" >/dev/null 2>&1 && echo answers || echo fails
}
echo "trust=${MISE_YES:-} git=${GIT_TERMINAL_PROMPT:-} stdin=$line git-askpass=$(askpass "${GIT_ASKPASS:-}") sudo-askpass=$(askpass "${SUDO_ASKPASS:-}")"
MISE
printf '#!/usr/bin/env bash\necho "sudo $*"\n' >"$scratch/bin/sudo"
chmod +x "$scratch/bin/mise" "$scratch/bin/sudo"

{
  cat <<'STUBS'
set -euo pipefail
ASSUME_YES="$1"
editor_cli() { echo code; }
STUBS
  for fn in prevent_tool_prompts run_tool_install; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  cat <<'DRIVE'
prevent_tool_prompts
run_tool_install "$2"
DRIVE
} >"$scratch/build.sh"

build() {
  printf 'answer\n' |
    env -u MISE_YES -u GIT_TERMINAL_PROMPT -u GIT_ASKPASS -u SUDO_ASKPASS PATH="$scratch/bin:$PATH" \
      bash "$scratch/build.sh" "$1" "$scratch/tool" 2>&1 || true
}

report "under --yes a tool build cannot ask anything" \
  "trust=1 git=0 stdin=nothing git-askpass=fails sudo-askpass=fails" "$(build true)"
report "without --yes only mise's trust question and git's login prompt are off" \
  "trust=1 git=0 stdin=answer git-askpass=unset sudo-askpass=unset" "$(build false)"

order="$(sed -n '/^main() {$/,/^}$/p' "$REPO_DIR/install.sh" |
  grep -oE 'cd "\$REPO_DIR"$|prevent_tool_prompts$|ask "' | head -3 | paste -sd ' ' -)"
report "main turns the questions off inside the repo before its first ask" \
  'cd "$REPO_DIR" prevent_tool_prompts ask "' "$order"

{
  echo 'set -euo pipefail'
  sed -n '/^apt_get() {$/,/^}$/p' "$REPO_DIR/shell/install-tools.sh"
  echo 'apt_get update'
} >"$scratch/apt.sh"

apt() {
  env -u SUDO_ASKPASS PATH="$scratch/bin:$PATH" "$@" bash "$scratch/apt.sh" 2>&1 || true
}

report "sudo uses the failing askpass program when one is set" \
  "sudo -A DEBIAN_FRONTEND=noninteractive apt-get update" "$(apt SUDO_ASKPASS=/usr/bin/false)"
report "sudo asks as usual when none is set" \
  "sudo DEBIAN_FRONTEND=noninteractive apt-get update" "$(apt)"
report "install-tools.sh reaches apt-get only through apt_get" \
  0 "$(grep -cE '^[^"]*sudo apt-get' "$REPO_DIR/shell/install-tools.sh" || true)"

exit "$FAIL"
