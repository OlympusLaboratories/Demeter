#!/usr/bin/env bash

skip_unless_os() {
  if [[ "$(uname -s)" != "$1" ]]; then
    echo "  skip — $2 runs only on $1"
    exit 0
  fi
}
