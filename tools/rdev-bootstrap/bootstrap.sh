#!/usr/bin/env bash
set -uo pipefail

REPOS=(
  "Demeter|https://github.com/OlympusLaboratories/Demeter.git"
  "gridmatic-dev|https://gitlab.com/gridmatic/foundation/gridmatic-dev.git"
  "tlaloc|https://gitlab.com/gridmatic/tlaloc.git"
  "tlaloc-env|https://gitlab.com/gridmatic/tlaloc-env.git"
  "ftl-platform|https://gitlab.com/gridmatic/foundation/ftl-platform.git"
  "gridops|git@gitlab.com:gridmatic/foundation/gridops.git"
  "ftl-rules|git@gitlab.com:gridmatic/foundation/ftl-rules.git"
)

MISE_CONFIGS=(
  mise.toml .mise.toml
  mise/config.toml .mise/config.toml
  .config/mise.toml .config/mise/config.toml
  .tool-versions
)

STATE_DIR="$HOME/.rdev-bootstrap"
FAILED_FILE="$STATE_DIR/failed"
DONE_FILE="$STATE_DIR/done"
LOCK_FILE="$STATE_DIR/demeter.lock"
REFRESHED_FILE="$STATE_DIR/refreshed"
REFRESH_FAILED_FILE="$STATE_DIR/refresh-failed"
REFRESH_LOG="$STATE_DIR/refresh.log"
SETUP_TIMEOUT="${RDEV_BOOTSTRAP_SETUP_TIMEOUT:-1200}"
MIN_CPUS="${RDEV_BOOTSTRAP_MIN_CPUS:-4}"
MIN_MEM_GIB="${RDEV_BOOTSTRAP_MIN_MEM_GIB:-4}"
MEMINFO="${RDEV_BOOTSTRAP_MEMINFO:-/proc/meminfo}"
CGROUP_MEM="${RDEV_BOOTSTRAP_CGROUP_MEM:-/sys/fs/cgroup/memory.max}"
BOOT_ID="${RDEV_BOOTSTRAP_BOOT_ID:-/proc/sys/kernel/random/boot_id}"
INIT_STAT="${RDEV_BOOTSTRAP_INIT_STAT:-/proc/1/stat}"

force=0
[[ "${1:-}" == "--force" ]] && force=1

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

rdev_setup_done() {
  local dir="$1" hash
  hash="$(printf '%s' "$dir" | sha256sum | cut -c1-16)"
  [[ -f "$HOME/.rdev-project-state/$hash.postcreate" ]]
}

has_mise_config() {
  local dir="$1" f
  for f in "${MISE_CONFIGS[@]}"; do
    [[ -e "$dir/$f" ]] && return 0
  done
  return 1
}

read_post_create() {
  local dir="$1" f
  for f in rdev.yaml rdev.yml; do
    [[ -f "$dir/$f" ]] || continue
    MISE_YES=1 mise exec yq@latest -- yq '[.postCreate] | flatten | .[] | select(. != null)' "$dir/$f" 2>/dev/null
    return
  done
}

run_hook_script() {
  local dir="$1" script
  script="set -e"$'\n'"cd $(printf '%q' "$dir")"$'\n'"$2"
  bash -c "$script"
}

setup_repo() {
  local name="$1" dir="$2" commands
  if has_mise_config "$dir"; then
    log "$name: mise install"
    ( cd "$dir" && MISE_YES=1 mise trust >/dev/null && mise install ) || {
      log "$name: mise install FAILED"
      return 1
    }
  fi
  commands="$(read_post_create "$dir")"
  if [[ -z "$commands" ]]; then
    log "$name: no rdev.yaml postCreate hooks"
    return 0
  fi
  log "$name: running rdev.yaml postCreate hooks"
  run_hook_script "$dir" "$commands" || {
    log "$name: postCreate hooks FAILED"
    return 1
  }
}

memory_kib() {
  local kib limit
  kib="$(awk '$1 == "MemTotal:" {print $2}' "$MEMINFO")"
  limit="$(cat "$CGROUP_MEM" 2>/dev/null)"
  if [[ "$limit" =~ ^[0-9]+$ ]] && (( limit / 1024 < kib )); then
    kib=$(( limit / 1024 ))
  fi
  echo "$kib"
}

boot_key() {
  echo "$(<"$BOOT_ID") $(sed 's/.*) //' "$INIT_STAT" | cut -d' ' -f20)"
}

refresh() {
  mkdir -p "$STATE_DIR"
  [[ "$(boot_key)" == "$(cat "$REFRESHED_FILE" 2>/dev/null)" ]] && return
  if ! flock -n "$LOCK_FILE" true; then
    echo "rdev refresh: still running — tail -f $REFRESH_LOG"
    return
  fi
  rm -f "$REFRESH_FAILED_FILE"
  echo "rdev refresh: updating Demeter in the background — tail -f $REFRESH_LOG"
  setsid -f "${BASH_SOURCE[0]}" --refresh-run </dev/null >>"$REFRESH_LOG" 2>&1
}

refresh_problem() {
  log "refresh: $*"
  echo "$*" >>"$REFRESH_FAILED_FILE"
}

move_to_upstream() {
  local dir="$1" default="$2" target="origin/$2"
  if git -C "$dir" merge-base --is-ancestor HEAD "$target"; then
    git -C "$dir" merge --ff-only --quiet "$target" ||
      refresh_problem "not updated: git refused to fast-forward $default to $target"
  elif ! git -C "$dir" rebase --quiet "$target"; then
    git -C "$dir" rebase --abort
    refresh_problem "not updated: local commits on $default conflict with $target; resolve with: git -C $dir rebase $target"
  fi
}

update_checkout() {
  local dir="$1" default branch path collisions=() edits ref
  if ! timeout 120 git -C "$dir" fetch --quiet origin; then
    refresh_problem "not updated: git fetch failed"
    return
  fi
  default="$(git -C "$dir" symbolic-ref --quiet --short refs/remotes/origin/HEAD)"
  default="${default#origin/}"
  branch="$(git -C "$dir" symbolic-ref --quiet --short HEAD)"
  if [[ -z "$default" ]]; then
    refresh_problem "not updated: origin/HEAD is not set; fix with: git -C $dir remote set-head origin --auto"
    return
  fi
  if [[ "$branch" != "$default" ]]; then
    refresh_problem "not updated: $dir is on ${branch:-a detached HEAD}, not $default; the installer runs on that checkout in its current state"
    return
  fi
  while IFS= read -r path; do
    [[ -e "$dir/$path" || -L "$dir/$path" ]] && collisions+=("$path")
  done < <(git -C "$dir" diff --name-only --no-renames --diff-filter=A HEAD "origin/$default")
  if [[ ${#collisions[@]} -gt 0 ]]; then
    refresh_problem "not updated: origin/$default adds ${collisions[*]}, which exist in $dir but are not tracked; move them aside"
    return
  fi
  git -C "$dir" merge --ff-only --quiet "origin/$default" 2>/dev/null && return
  if ! edits="$(git -C "$dir" stash create "rdev refresh")"; then
    refresh_problem "not updated: git could not save the local edits in $dir"
    return
  fi
  if [[ -z "$edits" ]]; then
    move_to_upstream "$dir" "$default"
    return
  fi
  ref="refs/rdev-refresh/local-$(date -u +%Y%m%dT%H%M%SZ)"
  if ! git -C "$dir" update-ref "$ref" "$edits" || ! git -C "$dir" reset --quiet --hard; then
    refresh_problem "not updated: git could not set the local edits aside in $dir"
    return
  fi
  move_to_upstream "$dir" "$default"
  if git -C "$dir" stash apply --quiet "$edits"; then
    git -C "$dir" update-ref -d "$ref"
  else
    git -C "$dir" reset --quiet --hard
  fi
}

report_kept_edits() {
  local dir="$1" ref
  while IFS= read -r ref; do
    refresh_problem "local edits that did not re-apply are kept in $ref; restore them with: git -C $dir stash apply $ref && git -C $dir update-ref -d $ref"
  done < <(git -C "$dir" for-each-ref --format='%(refname)' refs/rdev-refresh/)
}

refresh_run() {
  local dir="$HOME/Demeter" status
  mkdir -p "$STATE_DIR"
  exec 9>"$LOCK_FILE"
  if ! flock -n 9; then
    log "refresh: another Demeter setup holds $LOCK_FILE, skipping"
    return
  fi
  echo "rdev refresh: logging to $REFRESH_LOG"
  exec >"$REFRESH_LOG" 2>&1
  : >"$REFRESH_FAILED_FILE"
  export PATH="$PATH:/usr/local/bin:$HOME/.local/share/mise/shims" GIT_TERMINAL_PROMPT=0
  log "refresh: updating $dir"
  update_checkout "$dir"
  report_kept_edits "$dir"
  if [[ -z "$(read_post_create "$dir")" ]]; then
    refresh_problem "no postCreate read from rdev.yaml, so the installer did not run"
  else
    timeout "$SETUP_TIMEOUT" "${BASH_SOURCE[0]}" --setup-one Demeter "$dir" </dev/null
    status=$?
    if [[ $status -eq 124 ]]; then
      refresh_problem "installer timed out after ${SETUP_TIMEOUT}s"
    elif [[ $status -ne 0 ]]; then
      refresh_problem "installer failed (exit $status)"
    fi
  fi
  boot_key >"$REFRESHED_FILE"
  if [[ -s "$REFRESH_FAILED_FILE" ]]; then
    log "refresh: finished with problems; rerun with: $dir/tools/rdev-bootstrap/bootstrap.sh --refresh-run"
  else
    log "refresh: done"
  fi
}

needs_bootstrap() {
  [[ $force -eq 1 || ! -f "$STATE_DIR/$1.done" ]]
}

clone_repo() {
  local name="$1" url="$2" dir="$HOME/$1"
  [[ -d "$dir/.git" ]] && return 0
  log "$name: cloning $url"
  git clone --progress "$url" "$dir" || {
    log "$name: clone FAILED"
    return 1
  }
}

handle_repo() {
  local name="$1" dir="$HOME/$1"
  local marker="$STATE_DIR/$name.done" lock=()

  if rdev_setup_done "$dir"; then
    log "$name: set up by rdev, skipping"
    : > "$marker"
    return 0
  fi

  [[ "$name" == Demeter ]] && lock=(flock -n -o -E 75 "$LOCK_FILE")
  log "$name: running setup (timeout ${SETUP_TIMEOUT}s)"
  "${lock[@]+"${lock[@]}"}" timeout "$SETUP_TIMEOUT" "${BASH_SOURCE[0]}" --setup-one "$name" "$dir" </dev/null
  local status=$?
  if [[ $status -eq 75 ]]; then
    log "$name: a refresh holds $LOCK_FILE; this retries on the next login"
    return 1
  fi
  if [[ $status -eq 124 ]]; then
    log "$name: setup TIMED OUT after ${SETUP_TIMEOUT}s"
    return 1
  fi
  [[ $status -eq 0 ]] || return 1
  : > "$marker"
  [[ "$name" == Demeter ]] && boot_key > "$REFRESHED_FILE"
  log "$name: done"
}

main() {
  mkdir -p "$STATE_DIR"
  : > "$FAILED_FILE"
  rm -f "$DONE_FILE"

  log "rdev bootstrap starting (${#REPOS[@]} repos)"
  local entry name url cpus mem_kib small=0 pending=() skipped=()
  cpus="$(nproc --all)"
  mem_kib="$(memory_kib)"
  (( cpus < MIN_CPUS || mem_kib < MIN_MEM_GIB * 1048576 )) && small=1
  for entry in "${REPOS[@]}"; do
    name="${entry%%|*}"
    url="${entry#*|}"
    if ! needs_bootstrap "$name"; then
      log "$name: already bootstrapped, skipping"
    elif [[ $small -eq 1 && "$name" != Demeter ]]; then
      skipped+=("$name")
    elif clone_repo "$name" "$url"; then
      pending+=("$name")
    else
      echo "$name" >> "$FAILED_FILE"
    fi
  done
  [[ ${#skipped[@]} -gt 0 ]] &&
    log "instance too small ($cpus CPUs, $(( mem_kib / 1024 )) MiB; needs $MIN_CPUS CPUs, $(( MIN_MEM_GIB * 1024 )) MiB): skipped ${skipped[*]}"

  for name in "${pending[@]+"${pending[@]}"}"; do
    handle_repo "$name" || echo "$name" >> "$FAILED_FILE"
  done

  if [[ -s "$FAILED_FILE" ]]; then
    log "finished with failures: $(tr '\n' ' ' < "$FAILED_FILE")"
    log "these retry on the next login; force everything with: $0 --force"
  elif [[ ${#skipped[@]} -gt 0 ]]; then
    log "finished; skipped repos are cloned on the first login after a resize"
  else
    log "finished, all repos ready"
    : > "$DONE_FILE"
  fi
  return 0
}

case "${1:-}" in
  --setup-one) setup_repo "$2" "$3"; exit ;;
  --refresh) refresh; exit 0 ;;
  --refresh-run) refresh_run; exit 0 ;;
esac

main "$@"
