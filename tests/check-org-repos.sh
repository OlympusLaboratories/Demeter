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
check-org-repos drives the organization step of install.sh under `set -e`, with
planted repositories, a stub gh and no network, under this bash and /bin/bash.
It asserts:

  on a Mac
  1. a listed repository with no clone is cloned beside the Demeter checkout,
     and a clean clone that is behind moves to the new commit
  2. a clone with uncommitted changes, with commits of its own, on a branch
     with no upstream, or of another repository, and a folder that is no clone,
     stay as they are; each is a warning and never a failed step
  3. a clone or a fetch that fails is one failed step with its retry command,
     and the repositories after it are still handled
  4. a failed or an empty listing is one failed step, and nothing is cloned
  5. the Demeter checkout never moves, also when the installer runs from one of
     its worktrees, and clones still land beside the main checkout
  6. a checkout outside the home folder is one line that names the organization
     once, and gh never runs, so a scratch HOME never reaches the real clones
  7. answering no runs nothing, and ssh is never allowed to ask

  on the Pi
  8. repos-sync runs once, with no arguments and with REPOS_ORG from the
     profile's file, and neither gh nor git runs
  9. a repos-sync that fails, hangs or is missing is one warning and never a
     failed step, because a failed step there skips a service restart

  in every profile
  10. a profile without .github-org prints nothing and runs nothing, and the
     dotfile loop never links that file into the home folder
  11. every .github-org that ships holds one organization name, and at least
     one ships
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-org-repos.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$scratch"' EXIT
export GIT_CONFIG_GLOBAL="$scratch/gitconfig" GIT_CONFIG_SYSTEM=/dev/null
git config --global user.email test@example.invalid
git config --global user.name test
git config --global commit.gpgsign false
git config --global init.defaultBranch main
git config --global include.path "$scratch/planted-url"

{
  cat <<'STUBS'
set -euo pipefail
REPO_DIR="$1" user_dir="$2" home="$3" machine="$4" profile=planted BOLD="" RESET=""
info() { echo "info:$*"; }
bold() { echo "bold:$*"; }
success() { echo "success:$*"; }
warn() { echo "warn:$*"; }
error() { :; }
STALE_LEFT=()
INSTALL_FAILED=()
STUBS
  grep -E '^(ORG_REPO|PI_REPOS)_TIMEOUT=' "$REPO_DIR/install.sh"
  for fn in shell_command fail_step run_contained_save run_contained ask run_with_timeout sync_org_repo sync_org_repos; do
    sed -n "/^$fn() {\$/,/^}\$/p" "$REPO_DIR/install.sh"
  done
  echo 'step() {'
  sed -n '/^  local org_file=/,/^  fi$/p' "$REPO_DIR/install.sh"
  cat <<'DRIVE'
}
step
for line in ${INSTALL_FAILED[@]+"${INSTALL_FAILED[@]}"}; do
  echo "failed:$line"
done
echo reached
DRIVE
} >"$scratch/drive.sh"

mkdir -p "$scratch/bin" "$scratch/pi" "$scratch/pi-missing" "$scratch/own" "$scratch/plain"
echo Org >"$scratch/own/.github-org"
cat >"$scratch/bin/gh" <<'GH'
#!/usr/bin/env bash
echo "gh $* ssh=$GIT_SSH_COMMAND" >>"$CALLS"
[[ -z "${GH_FAILS:-}" ]] || exit 4
cat "$NAMES"
GH
for tool in gh git; do
  printf '#!/usr/bin/env bash\necho "%s $*" >>"$CALLS"\n' "$tool" >"$scratch/pi/$tool"
done
cp "$scratch/pi/gh" "$scratch/pi/git" "$scratch/pi-missing/"
cat >"$scratch/pi/repos-sync" <<'SYNC'
#!/usr/bin/env bash
echo "repos-sync args=$# org=$REPOS_ORG ssh=$GIT_SSH_COMMAND" >>"$CALLS"
[[ -z "${SYNC_HANGS:-}" ]] || sleep 30
exit "${SYNC_EXIT:-0}"
SYNC
chmod +x "$scratch"/bin/* "$scratch"/pi/* "$scratch"/pi-missing/*

commit() { git -C "$1" commit -q --allow-empty -m "$2"; }
head_of() { git -C "$1" rev-parse HEAD; }

plant() {
  local name
  up="$1/up/Org" home="$1/home"
  mkdir -p "$up" "$home/Plain"
  printf '[url "file://%s/up/"]\n\tinsteadOf = git@github.com:\n' "$1" >"$scratch/planted-url"
  for name in Demeter Behind Dirty Diverged NoUpstream Moved New; do
    git init -q "$up/$name.git"
    commit "$up/$name.git" one
    [[ "$name" == New ]] || git clone -q "git@github.com:Org/$name.git" "$home/$name"
  done
  git clone -q "git@github.com:Org/Behind.git" "$home/Other"
  git -C "$home/Demeter" worktree add -q "$home/Demeter/.claude/worktrees/w" -b w
  echo mine >"$home/Dirty/mine"
  echo mine >"$home/Plain/mine"
  commit "$home/Diverged" mine
  git -C "$home/NoUpstream" checkout -q -b local
  for name in Demeter Behind Dirty Diverged NoUpstream; do
    commit "$up/$name.git" two
  done
  rm -rf "$up/Moved.git"
  printf '%s\n' Gone Moved Demeter Behind Dirty Diverged NoUpstream Other Plain New >"$scratch/names"
}

drive() {
  local shell="$1" path="$2"
  shift 2
  : >"$scratch/calls"
  env CALLS="$scratch/calls" NAMES="$scratch/names" PATH="$path" "$shell" "$scratch/drive.sh" "$@" 2>&1
}
calls() { grep -c . "$scratch/calls" || true; }
lines() { grep -c "^$1" <<<"$out" || true; }

shells=("$BASH")
[[ /bin/bash -ef "$BASH" ]] || shells+=(/bin/bash)
mac="$scratch/bin:$PATH"
for shell in "${shells[@]}"; do
  bash="bash $("$shell" -c 'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"')"
  root="$scratch/${bash// /-}"
  plant "$root"
  export ASSUME_YES=true

  demeter="$(head_of "$home/Demeter")"
  out="$(drive "$shell" "$mac" "$home/Demeter" "$scratch/own" "$root" mac)" || out=aborted
  [[ "$out" == *reached && "$(head_of "$home/New")" == "$(head_of "$up/New.git")" &&
     "$(head_of "$home/Behind")" == "$(head_of "$up/Behind.git")" &&
     "$out" == *"success:Cloned $home/New"* && "$out" == *"success:Updated: $home/Behind "* ]] && v=ok || v=bad
  check "$bash: a missing repository is cloned beside Demeter, and a clean clone that is behind moves" "$v"

  v=ok
  for name in Dirty Diverged NoUpstream; do
    [[ "$(head_of "$home/$name")" != "$(head_of "$up/$name.git")" &&
       "$(git -C "$home/$name" rev-parse origin/main)" == "$(head_of "$up/$name.git")" &&
       "$out" == *"warn:Fetched $home/$name but did not move it: "* ]] || v=bad
  done
  [[ "$(git -C "$home/Other" rev-parse origin/main)" != "$(head_of "$up/Behind.git")" &&
     "$(ls -A "$home/Plain")" == mine && -f "$home/Dirty/mine" &&
     "$out" == *"warn:Left $home/Other alone"* && "$out" == *"warn:Left $home/Plain alone"* &&
     "$(lines warn:)" -eq 5 ]] || v=bad
  check "$bash: a dirty, diverged, no-upstream or foreign clone and a plain folder stay as they are, with a warning each" "$v"

  [[ "$(lines failed:)" -eq 2 &&
     "$out" == *"failed:$home/Gone was not cloned (fatal: "*"Retry with: git clone git@github.com:Org/Gone.git $home/Gone"* &&
     "$out" == *"failed:$home/Moved was not updated (fatal: "*"Retry with: git -C $home/Moved fetch origin"* &&
     ! -e "$home/Gone" ]] && v=ok || v=bad
  check "$bash: a failed clone and a failed fetch are the only failed steps, each with a retry, and later repositories are handled" "$v"

  [[ "$(head_of "$home/Demeter")" == "$demeter" && "$out" == *"info:Not updating $home/Demeter: "* ]] && v=ok || v=bad
  rm -rf "$home/New"
  out="$(drive "$shell" "$mac" "$home/Demeter/.claude/worktrees/w" "$scratch/own" "$root" mac)" || out=aborted
  [[ "$v" == ok && "$out" == *reached && "$(head_of "$home/Demeter")" == "$demeter" && -d "$home/New/.git" &&
     "$(head_of "$home/Demeter/.claude/worktrees/w")" == "$demeter" &&
     "$(ls -A "$home/Demeter/.claude/worktrees")" == w && "$out" == *"success:Current: $home/Behind on main"* ]] && v=ok || v=bad
  check "$bash: Demeter never moves, and a run from its worktree still uses the folder beside the main checkout" "$v"

  [[ "$(calls)" -eq 1 && "$(<"$scratch/calls")" == "gh repo list Org --no-archived "*"BatchMode=yes"* ]] && v=ok || v=bad
  check "$bash: gh lists the unarchived repositories once, and ssh may not ask" "$v"

  rm -rf "$home/New"
  out="$(GH_FAILS=1 drive "$shell" "$mac" "$home/Demeter" "$scratch/own" "$root" mac)" || out=aborted
  [[ "$out" == *reached && "$(lines failed:)" -eq 1 && "$out" == *"gh auth status"* && ! -e "$home/New" ]] && v=ok || v=bad
  cp "$scratch/names" "$scratch/names.full"
  : >"$scratch/names"
  out="$(drive "$shell" "$mac" "$home/Demeter" "$scratch/own" "$root" mac)" || out=aborted
  [[ "$v" == ok && "$out" == *reached && "$(lines failed:)" -eq 1 && ! -e "$home/New" ]] && v=ok || v=bad
  mv "$scratch/names.full" "$scratch/names"
  check "$bash: a failed and an empty listing are each one failed step, and nothing is cloned" "$v"

  out="$(drive "$shell" "$mac" "$home/Demeter" "$scratch/own" "$root/elsewhere" mac)" || out=aborted
  [[ "$out" == *reached && "$(calls)" -eq 0 && "$(grep -c Org <<<"$out")" -eq 1 && "$(lines warn:)" -eq 1 &&
     "$(lines failed:)" -eq 0 && ! -e "$home/New" ]] && v=ok || v=bad
  check "$bash: a checkout outside the home folder is one line that names the organization, and gh never runs" "$v"

  out="$(ASSUME_YES=false drive "$shell" "$mac" "$home/Demeter" "$scratch/own" "$root" mac <<<n)" || out=aborted
  [[ "$out" == *reached && "$out" == *"info:Skipped."* && "$(calls)" -eq 0 && ! -e "$home/New" ]] && v=ok || v=bad
  check "$bash: answering no runs nothing" "$v"

  out="$(drive "$shell" "$mac" "$home/Demeter" "$scratch/plain" "$root" mac)" || out=aborted
  [[ "$out" == reached && "$(calls)" -eq 0 ]] && v=ok || v=bad
  check "$bash: a profile without the file prints nothing and runs nothing" "$v"

  pi="$scratch/pi:/usr/bin:/bin"
  out="$(drive "$shell" "$pi" "$home/Demeter" "$scratch/own" "$root" pi)" || out=aborted
  [[ "$out" == *reached && "$(calls)" -eq 1 && "$(<"$scratch/calls")" == "repos-sync args=0 org=Org "*"BatchMode=yes"* &&
     "$(lines warn:)" -eq 0 && "$(lines failed:)" -eq 0 ]] && v=ok || v=bad
  check "$bash: on the Pi, repos-sync runs once for every repository, and neither gh nor git runs" "$v"

  v=ok
  for want in 1 124 127; do
    case "$want" in
      1) out="$(SYNC_EXIT=1 drive "$shell" "$pi" "$home/Demeter" "$scratch/own" "$root" pi)" || out=aborted ;;
      124) out="$(SYNC_HANGS=1 PI_REPOS_TIMEOUT=1 drive "$shell" "$pi" "$home/Demeter" "$scratch/own" "$root" pi)" || out=aborted ;;
      127) out="$(drive "$shell" "$scratch/pi-missing:/usr/bin:/bin" "$home/Demeter" "$scratch/own" "$root" pi)" || out=aborted ;;
    esac
    [[ "$out" == *reached && "$out" == *"warn:repos-sync exited $want, "* && "$(lines warn:)" -eq 1 &&
       "$(lines failed:)" -eq 0 && "$(grep -cE '^(gh|git) ' "$scratch/calls" || true)" -eq 0 ]] || v=bad
  done
  check "$bash: on the Pi, a repos-sync that fails, hangs or is missing is one warning and no failed step" "$v"
done

touch "$scratch/own/.rc"
{
  cat <<'STUBS'
set -euo pipefail
user_dir="$1" home=home machine=mac
should_skip() { return 1; }
is_rdev_managed() { return 1; }
link_file() { echo "$2"; }
loop() {
STUBS
  sed -n '/^  for src in "\$user_dir"\/\.\*; do$/,/^  done$/p' "$REPO_DIR/install.sh"
  printf '}\nloop\n'
} >"$scratch/loop.sh"
[[ "$("$BASH" "$scratch/loop.sh" "$scratch/own")" == home/.rc ]] && v=ok || v=bad
check "the dotfile loop links the other dotfiles and never .github-org" "$v"

names="$(cd "$REPO_DIR/tests" && python3 -c 'import profile_discovery; print("\n".join(profile_discovery.names()))')"
shipped=0
v=ok
while IFS= read -r profile; do
  file="$REPO_DIR/profiles/$profile/.github-org"
  [[ -e "$file" || -L "$file" ]] || continue
  shipped=$((shipped + 1))
  [[ -f "$file" && "$(<"$file")" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$ ]] || { v=bad; echo "         $profile"; }
done <<<"$names"
[[ "$shipped" -gt 0 ]] || v=bad
check "each of the $shipped .github-org files that ship holds one organization name" "$v"

echo ""
if [[ "$FAIL" -gt 0 ]]; then
  echo "check-org-repos: failed"
  exit 1
fi
echo "check-org-repos: all assertions hold"
