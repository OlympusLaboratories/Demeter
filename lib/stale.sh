#!/usr/bin/env bash

if [[ -n "${__DEMETER_STALE_LIB:-}" ]]; then
  return 0
fi
__DEMETER_STALE_LIB=1

stale_search_dirs() {
  local dir data="${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}"
  local IFS=:
  for dir in $PATH; do
    [[ -n "$dir" ]] && echo "$dir"
  done
  printf '%s\n' /opt/homebrew/bin /usr/local/bin /usr/bin \
    "$HOME/.local/bin" "$HOME/.npm-global/bin" "$HOME/.claude/local" \
    "$HOME/.bun/bin" "$HOME/.volta/bin" "$HOME/Library/pnpm" "$HOME/.local/share/pnpm"
  for dir in "$data"/installs/node/*/bin; do
    [[ -d "$dir" ]] && echo "$dir"
  done
  return 0
}

stale_mise_version_dir() {
  local where
  where="$(mise where "$1" 2>/dev/null)" && [[ -d "$where" ]] || return 1
  realpath "$where"
}

stale_mise_data() {
  local where
  where="$(stale_mise_version_dir "$1")" || return 1
  echo "${where%/*/*/*}"
}

stale_tool_bins() {
  local dir path
  while IFS= read -r dir; do
    [[ -d "$dir" ]] || continue
    for path in "$dir"/*; do
      [[ -f "$path" && -x "$path" ]] && echo "${path##*/}"
    done
  done < <(mise bin-paths "$1" 2>/dev/null)
  return 0
}

stale_npm_package() {
  case "$1" in
    claude-code) echo "@anthropic-ai/claude-code" ;;
    npm:*) echo "${1#npm:}" ;;
  esac
}

stale_json_version() {
  [[ -f "$1" ]] || { echo "?"; return 0; }
  local version
  version="$(sed -n 's/^[[:space:]]*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$1" | head -n 1)"
  echo "${version:-?}"
}

stale_inside_other_tool_install() {
  [[ "$1" =~ /installs/([^/]+)/[^/]+/ ]] || return 1
  [[ "${BASH_REMATCH[1]}" != node && "${BASH_REMATCH[1]}" != nodejs ]]
}

stale_classify() {
  local tool="$1" real="$2" home pkg prefix rest
  home="$(realpath "$HOME" 2>/dev/null || echo "$HOME")"
  pkg="$(stale_npm_package "$tool")"
  if stale_inside_other_tool_install "$real"; then
    printf 'unknown\t-\t?\t-\n'
  elif [[ -n "$pkg" && "$real" == */lib/node_modules/"$pkg"/* ]]; then
    prefix="${real%%/lib/node_modules/"$pkg"/*}"
    printf 'npm\t%s\t%s\t%s\n' "$pkg" "$(stale_json_version "$prefix/lib/node_modules/$pkg/package.json")" "$prefix"
  elif [[ "$real" == */Caskroom/"$tool"/* ]]; then
    rest="${real#*/Caskroom/"$tool"/}"
    printf 'cask\t%s\t%s\t%s\n' "$tool" "${rest%%/*}" "${real%%/Caskroom/*}"
  elif [[ "$tool" == claude-code && "$real" == "$home/.local/share/claude/versions/"* ]]; then
    rest="${real#"$home/.local/share/claude/versions/"}"
    printf 'native\tclaude\t%s\t%s\n' "${rest%%/*}" "$home/.local/share/claude"
  elif [[ "$tool" == claude-code && "$real" == "$home/.claude/local/"* ]]; then
    printf 'local\tclaude\t%s\t%s\n' "$(stale_json_version "$home/.claude/local/node_modules/$pkg/package.json")" "$home/.claude/local"
  else
    printf 'unknown\t-\t?\t-\n'
  fi
}

stale_copies() {
  local tool="$1" where installs shims bin dir path real seen=$'\n'
  shift
  where="$(stale_mise_version_dir "$tool")" || return 0
  installs="${where%/*}"
  shims="${where%/*/*/*}/shims"
  while IFS= read -r bin; do
    for dir in "$@"; do
      path="$dir/$bin"
      [[ -f "$path" && -x "$path" ]] || continue
      [[ "$(realpath "$dir" 2>/dev/null)" == "$shims" ]] && continue
      real="$(realpath "$path" 2>/dev/null)" || continue
      [[ "$real" == "$installs"/* ]] && continue
      [[ "$seen" == *$'\n'"$real"$'\n'* ]] && continue
      seen+="$real"$'\n'
      printf '%s\t%s\n' "$(stale_classify "$tool" "$real")" "$path"
    done
  done < <(stale_tool_bins "$tool")
  return 0
}

stale_remove_command() {
  local kind="$1" id="$2" prefix="$3" path="$4"
  case "$kind" in
    npm)
      if [[ -x "$prefix/bin/npm" ]]; then
        printf '%q uninstall -g %q\n' "$prefix/bin/npm" "$id"
      else
        printf 'npm uninstall -g --prefix %q %q\n' "$prefix" "$id"
      fi
      ;;
    cask) printf 'brew uninstall --cask %q\n' "$id" ;;
    native) printf 'rm -f %q && rm -rf %q\n' "$path" "$prefix" ;;
    local) printf 'rm -rf %q\n' "$prefix" ;;
    *) return 1 ;;
  esac
}
