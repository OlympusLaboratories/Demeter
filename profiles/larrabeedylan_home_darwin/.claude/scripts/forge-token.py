#!/usr/bin/env python3
import json
import os
import re
import sys

ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*?)\s*$")
SHELL_SYNTAX = re.compile(r"[$`\\]")


def literal(raw):
    if len(raw) >= 2 and raw[0] == raw[-1] == "'":
        return raw[1:-1]
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        inner = raw[1:-1]
        return None if SHELL_SYNTAX.search(inner) else inner
    return None if SHELL_SYNTAX.search(raw) or re.search(r"[\s'\"]", raw) else raw


def from_secrets(name, path):
    raw = None
    try:
        with open(path) as handle:
            for line in handle:
                match = ASSIGNMENT.match(line)
                if match and match.group(1) == name:
                    raw = match.group(2)
    except OSError:
        pass
    if raw is None:
        return None, False
    value = literal(raw)
    return value, value is None


def from_mcp(name, server, path):
    try:
        with open(path) as handle:
            value = json.load(handle)["mcpServers"][server]["env"][name]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, str) else None


def secrets_path():
    return os.path.join(os.path.expanduser("~"), ".secrets")


def mcp_path():
    return os.path.join(os.path.expanduser("~"), ".claude", ".mcp.json")


def main(argv):
    if len(argv) not in (2, 4) or (len(argv) == 4 and argv[2] != "--mcp-server"):
        print("usage: forge-token.py <NAME> [--mcp-server <server>]", file=sys.stderr)
        return 2
    name = argv[1]
    secrets = secrets_path()
    value, refused = from_secrets(name, secrets)
    if not value and len(argv) == 4:
        value = from_mcp(name, argv[3], mcp_path())
    if value:
        sys.stdout.write(value)
        return 0
    if refused:
        print('%s sets %s in a form this reader does not evaluate. Write it as: export %s="<value>"'
              % (secrets, name, name), file=sys.stderr)
        return 1
    print('%s is not set in %s. Add the line: export %s="<value>"' % (name, secrets, name), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
