#!/usr/bin/env bash
# Third-party skills named in _vendor/skills.txt, fetched into a gitignored
# cache. Sourced, never executed. Pure in the sense lib/AGENTS.md means: it
# fetches and echoes, and never prints through the callers' helpers.

if [[ -n "${__DEMETER_VENDOR_LIB:-}" ]]; then
  return 0
fi
__DEMETER_VENDOR_LIB=1

VENDOR_FETCH_TIMEOUT="${VENDOR_FETCH_TIMEOUT:-120}"

vendor_rows() {
  [[ -f "$1" ]] || return 0
  awk '$1 !~ /^#/ && NF == 3 { print $1, $2, $3 }' "$1"
}

vendor_repo_urls() {
  vendor_rows "$1" | awk '!seen[$2]++ { print $2 }'
}

vendor_repo_dir() {
  local cache="$1" url="${2%/}" repo parent
  url="${url%.git}"
  repo="${url##*/}"
  parent="${url%/*}"
  parent="${parent##*/}"
  parent="${parent##*:}"
  echo "$cache/$parent-$repo"
}

vendor_git() {
  local limit=()
  if command -v timeout >/dev/null 2>&1; then
    limit=(timeout "$VENDOR_FETCH_TIMEOUT")
  elif command -v gtimeout >/dev/null 2>&1; then
    limit=(gtimeout "$VENDOR_FETCH_TIMEOUT")
  fi
  GIT_TERMINAL_PROMPT=0 ${limit[@]+"${limit[@]}"} \
    git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 "$@" </dev/null
}

vendor_has_paths() {
  local dir="$1" path
  shift
  for path in "$@"; do
    [[ -f "$dir/$path/SKILL.md" ]] || return 1
  done
}

vendor_sync_repo() {
  local manifest="$1" cache="$2" url="$3"
  local dir tmp before="-" latest path
  local paths=()
  dir="$(vendor_repo_dir "$cache" "$url")"
  while IFS= read -r path; do
    paths+=("$path")
  done < <(vendor_rows "$manifest" | awk -v url="$url" '$2 == url { print $3 }')
  [[ "${#paths[@]}" -gt 0 ]] || return 1

  if [[ -d "$dir/.git" ]]; then
    before="$(git --git-dir="$dir/.git" rev-parse --short HEAD 2>/dev/null || echo -)"
    latest="$(vendor_git ls-remote "$url" HEAD 2>/dev/null | cut -f1)" || return 1
    [[ -n "$latest" ]] || return 1
    if [[ "$(git --git-dir="$dir/.git" rev-parse HEAD 2>/dev/null)" == "$latest" ]] &&
       vendor_has_paths "$dir" "${paths[@]}"; then
      echo "$before $before"
      return 0
    fi
  fi

  mkdir -p "$cache" || return 1
  tmp="$(mktemp -d "$cache/.fetch.XXXXXX")" || return 1
  if vendor_git clone --quiet --depth 1 --filter=blob:none --sparse "$url" "$tmp/repo" >/dev/null 2>&1 &&
     vendor_git -C "$tmp/repo" sparse-checkout set "${paths[@]}" >/dev/null 2>&1 &&
     vendor_has_paths "$tmp/repo" "${paths[@]}"; then
    rm -rf "$dir"
    if mv "$tmp/repo" "$dir"; then
      rm -rf "$tmp"
      echo "$before $(git --git-dir="$dir/.git" rev-parse --short HEAD)"
      return 0
    fi
  fi
  rm -rf "$tmp"
  return 1
}

vendor_plan() {
  local manifest="$1" cache="$2" profile_skills="$3"
  local name url path src status
  while read -r name url path; do
    src="$(vendor_repo_dir "$cache" "$url")/$path"
    if [[ -f "$profile_skills/$name/SKILL.md" ]]; then
      status="collides"
    elif [[ -f "$src/SKILL.md" ]]; then
      status="ready"
    else
      status="missing"
    fi
    echo "$name $status $src"
  done < <(vendor_rows "$manifest")
}
