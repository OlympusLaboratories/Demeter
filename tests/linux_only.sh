#!/usr/bin/env bash

skip_if_not_linux() {
  if [[ "$(uname -s)" != Linux ]]; then
    echo "  skip — $1 runs only on Linux"
    exit 0
  fi
}
