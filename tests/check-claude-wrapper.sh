#!/usr/bin/env bash

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WRAPPER="$REPO_DIR/vscode/claude-wrapper.sh"

rules() {
  cat <<'RULES'
check-claude-wrapper drives vscode/claude-wrapper.sh against fake claude binaries
that print their arguments, and asserts:

  1. the bundled binary path the editor passes first is taken off and run, so
     it never reaches claude as a prompt
  2. AGENT_WATCH_CLAUDE_BIN still wins, and the editor's path is still taken off
  3. a first argument that is not a bundled binary path is passed through
  4. ANTHROPIC_API_KEY never reaches claude, with or without the thinking flag
RULES
}

case "${1:-}" in
  rules) rules; exit 0 ;;
  "") ;;
  *) echo "usage: tests/check-claude-wrapper.sh [rules]" >&2; exit 2 ;;
esac

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

fake() {
  mkdir -p "$(dirname "$1")"
  cat >"$1" <<FAKE
#!/bin/sh
if [ "\${1:-}" = --thinking-display ] && [ "\${2:-}" = __probe__ ]; then
  echo "invalid value; expected $3"
  exit 1
fi
printf '$2'
[ -z "\${ANTHROPIC_API_KEY+set}" ] || printf ' API_KEY'
printf ' [%s]' "\$@"
printf '\n'
FAKE
  chmod +x "$1"
}

editor="$scratch/ext/resources/native-binary/claude"
override="$scratch/override/claude"
plain="$scratch/plain/claude"
fake "$editor" editor summarized
fake "$override" override summarized
fake "$plain" plain disabled

run() {
  HOME="$scratch/home" PATH=/usr/bin:/bin ANTHROPIC_API_KEY=test-sentinel sh "$WRAPPER" "$@"
}

FAIL=0
expect() {
  if [ "$2" = "$3" ]; then
    echo "  ok   — $1"
  else
    echo "  FAIL — $1: got '$2', want '$3'"
    FAIL=1
  fi
}

expect "editor binary taken off and run" \
  "$(run "$editor" auth status)" \
  "editor [--thinking-display] [summarized] [auth] [status]"

expect "override wins, editor binary still taken off" \
  "$(AGENT_WATCH_CLAUDE_BIN="$override" run "$editor" auth status)" \
  "override [--thinking-display] [summarized] [auth] [status]"

expect "ordinary first argument passed through" \
  "$(AGENT_WATCH_CLAUDE_BIN="$override" run "$scratch/notes/claude" auth status)" \
  "override [--thinking-display] [summarized] [$scratch/notes/claude] [auth] [status]"

expect "API key dropped without the thinking flag" \
  "$(AGENT_WATCH_CLAUDE_BIN="$plain" run auth status)" \
  "plain [auth] [status]"

exit "$FAIL"
