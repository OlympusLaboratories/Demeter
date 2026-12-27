#!/usr/bin/env bash

if [[ -n "${__DEMETER_STALE_LIB:-}" ]]; then
  return 0
fi
__DEMETER_STALE_LIB=1

stale_account_home() {
  (unset HOME && echo ~)
}

stale_search_dirs() {
  local dir data="${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}"
  local IFS=:
  for dir in $PATH; do
    [[ -n "$dir" ]] && echo "$dir"
  done
  printf '%s\n' /opt/homebrew/bin /usr/local/bin /usr/bin \
    "$HOME/.local/bin" "$HOME/bin" "$HOME/go/bin" "${CARGO_HOME:-$HOME/.cargo}/bin" \
    "$HOME/.npm-global/bin" "$HOME/.claude/local" \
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

stale_capture() {
  local out
  if out="$("$@" && printf '\nscan-complete')" && [[ "$out" == *$'\n'scan-complete ]]; then
    printf '%s\n' "${out%$'\n'scan-complete}"
    return 0
  fi
  echo "$1 stopped before it finished." >&2
  return 1
}

stale_keg_row() {
  local kind="$1" room="$2" real="$3" prefix rest name
  prefix="${real%%/"$room"/*}"
  rest="${real#"$prefix/$room/"}"
  name="${rest%%/*}"
  rest="${rest#*/}"
  printf '%s\t%s\t%s\t%s\n' "$kind" "$name" "${rest%%/*}" "$prefix"
}

stale_classify() {
  local tool="$1" real="$2" path="$3" home dir pkg prefix rest name
  home="$(realpath "$HOME" 2>/dev/null || echo "$HOME")"
  dir="${path%/*}"
  pkg="$(stale_npm_package "$tool")"
  if stale_inside_other_tool_install "$real"; then
    printf 'unknown\t-\t?\t-\n'
  elif [[ "$real" == */Caskroom/*/*/* ]]; then
    stale_keg_row cask Caskroom "$real"
  elif [[ "$real" == */Cellar/*/*/* ]]; then
    stale_keg_row formula Cellar "$real"
  elif [[ "$real" == */lib/node_modules/*/* ]]; then
    prefix="${real%%/lib/node_modules/*}"
    rest="${real#"$prefix/lib/node_modules/"}"
    name="${rest%%/*}"
    if [[ "$name" == @* ]]; then
      rest="${rest#*/}"
      name="$name/${rest%%/*}"
    fi
    printf 'npm\t%s\t%s\t%s\n' "$name" "$(stale_json_version "$prefix/lib/node_modules/$name/package.json")" "$prefix"
  elif [[ "$tool" == claude-code && "$real" == "$home/.local/share/claude/versions/"* ]]; then
    rest="${real#"$home/.local/share/claude/versions/"}"
    printf 'native\tclaude\t%s\t%s\n' "${rest%%/*}" "$home/.local/share/claude"
  elif [[ "$tool" == claude-code && "$real" == "$home/.claude/local/"* ]]; then
    printf 'local\tclaude\t%s\t%s\n' "$(stale_json_version "$home/.claude/local/node_modules/$pkg/package.json")" "$home/.claude/local"
  elif [[ "$real" == */pipx/venvs/*/* ]]; then
    rest="${real#*/pipx/venvs/}"
    printf 'pipx\t%s\t?\t-\n' "${rest%%/*}"
  elif [[ "$real" == */uv/tools/*/* ]]; then
    rest="${real#*/uv/tools/}"
    printf 'uv\t%s\t?\t-\n' "${rest%%/*}"
  elif [[ "$dir" == "${CARGO_HOME:-$HOME/.cargo}/bin" ]] &&
    name="$(awk -v bin="\"${path##*/}\"" -F' = ' 'index($2, bin) { split($1, key, " "); print substr(key[1], 2) "\t" key[2]; exit }' "${dir%/bin}/.crates.toml" 2>/dev/null)" &&
    [[ -n "$name" ]]; then
    printf 'cargo\t%s\t-\n' "$name"
  elif command -v dpkg-query >/dev/null 2>&1 &&
    name="$(timeout 10 dpkg-query -S "$path" 2>/dev/null)" && [[ -n "$name" && "$name" != diversion* ]]; then
    name="${name%%$'\n'*}"
    name="${name%%: *}"
    name="${name%%,*}"
    printf 'dpkg\t%s\t?\t-\n' "${name%%:*}"
  elif [[ "$dir" == /usr/bin || "$dir" == /bin || "$dir" == /usr/sbin || "$dir" == /sbin ]]; then
    printf 'system\t-\t?\t-\n'
  elif [[ ! -L "$path" && ( "$dir" == /usr/local/bin || "$dir" == /opt/homebrew/bin ||
    "$dir" == "$HOME/.local/bin" || "$dir" == "$HOME/bin" || "$dir" == "$HOME/go/bin" ) ]]; then
    printf 'file\t%s\t?\t-\n' "${path##*/}"
  else
    printf 'unknown\t-\t?\t-\n'
  fi
}

stale_copies() {
  local tool="$1" where installs shims bins bin dir path real row seen=$'\n'
  shift
  where="$(stale_mise_version_dir "$tool")" || return 1
  installs="${where%/*}"
  shims="${where%/*/*/*}/shims"
  bins="$(stale_capture stale_tool_bins "$tool")" || return 1
  [[ -n "$bins" ]] || return 1
  while IFS= read -r bin; do
    for dir in "$@"; do
      path="$dir/$bin"
      [[ -f "$path" && -x "$path" ]] || continue
      [[ "$(realpath "$dir" 2>/dev/null)" == "$shims" ]] && continue
      real="$(realpath "$path" 2>/dev/null)" || continue
      [[ "$real" == "$installs"/* ]] && continue
      [[ "$seen" == *$'\n'"$real"$'\n'* ]] && continue
      seen+="$real"$'\n'
      row="$(stale_capture stale_classify "$tool" "$real" "$path")" || return 1
      case "${row%%$'\t'*}" in
        system) ;;
        unknown|npm|cask|formula|native|local|pipx|uv|cargo|dpkg|file) printf '%s\t%s\n' "$row" "$path" ;;
        *) echo "stale_classify named no known owner for $path: $row" >&2; return 1 ;;
      esac
    done
  done <<<"$bins"
  return 0
}

stale_owner_matches() {
  local tool="$1" id="$2" pkg name
  pkg="$(stale_npm_package "$tool")"
  [[ -n "$pkg" && "$id" == "$pkg" ]] && return 0
  [[ "$tool" != npm:* ]] || return 1
  name="${tool##*:}"
  name="${name##*/}"
  [[ "$id" == "$name" || "$id" == "$name"@* ]]
}

stale_remove_command() {
  local tool="$1" kind="$2" id="$3" prefix="$4" path="$5" brew=brew sudo=""
  case "$kind" in
    native|local|file) ;;
    *) stale_owner_matches "$tool" "$id" || return 1 ;;
  esac
  if [[ -x "$prefix/bin/brew" ]]; then
    brew="$prefix/bin/brew"
  fi
  case "$kind" in
    npm)
      if [[ -x "$prefix/bin/npm" ]]; then
        printf '%q uninstall -g %q\n' "$prefix/bin/npm" "$id"
      else
        printf 'npm uninstall -g --prefix %q %q\n' "$prefix" "$id"
      fi
      ;;
    cask) printf '%q uninstall --cask %q\n' "$brew" "$id" ;;
    formula) printf '%q uninstall --formula %q\n%q unlink %q\n' "$brew" "$id" "$brew" "$id" ;;
    native) printf 'rm -f %q && rm -rf %q\n' "$path" "$prefix" ;;
    local) printf 'rm -rf %q\n' "$prefix" ;;
    pipx) printf 'pipx uninstall %q\n' "$id" ;;
    uv) printf 'uv tool uninstall %q\n' "$id" ;;
    cargo) printf 'cargo uninstall %q\n' "$id" ;;
    dpkg) printf 'sudo apt-get remove %q\n' "$id" ;;
    file)
      [[ -w "${path%/*}" ]] || sudo="sudo "
      printf '%smv -f %q %q\n' "$sudo" "$path" "$path.stale"
      ;;
    *) return 1 ;;
  esac
}
