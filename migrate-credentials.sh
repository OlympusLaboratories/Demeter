#!/usr/bin/env python3
import glob
import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile

REPO = os.path.dirname(os.path.realpath(__file__))
MOVES = (
    ("GITHUB_PERSONAL_ACCESS_TOKEN", "github"),
    ("GITLAB_PERSONAL_ACCESS_TOKEN", "gitlab"),
)
USAGE = """usage: migrate-credentials.sh [--apply]

Moves GITHUB_PERSONAL_ACCESS_TOKEN (mcpServers.github.env) and
GITLAB_PERSONAL_ACCESS_TOKEN (mcpServers.gitlab.env) out of ~/.claude/.mcp.json
and into ~/.secrets as export NAME="value" lines. Without --apply it prints
what it would move and changes nothing. It never prints a value."""


def load_reader():
    pattern = os.path.join(REPO, "profiles", "*", ".claude", "scripts", "forge-token.py")
    copies = sorted(glob.glob(pattern))
    if not copies:
        sys.exit("no forge-token.py matches %s" % pattern)
    loader = importlib.machinery.SourceFileLoader("forge_token", copies[0])
    spec = importlib.util.spec_from_loader("forge_token", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def env_block(config, server):
    try:
        block = config["mcpServers"][server]["env"]
    except (KeyError, TypeError):
        return None
    return block if isinstance(block, dict) else None


def writable(reader, value):
    return (isinstance(value, str) and value != "" and not any(c in value for c in '"\r\n')
            and reader.literal('"%s"' % value) == value)


def ends_with_newline(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return True
    with open(path, "rb") as handle:
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) == b"\n"


def append_lines(path, moves):
    text = "".join('export %s="%s"\n' % (name, value) for name, _server, value in moves)
    if not ends_with_newline(path):
        text = "\n" + text
    descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        os.write(descriptor, text.encode())
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def replace_json(path, config):
    target = os.path.realpath(path)
    descriptor, temporary = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".mcp.json.")
    try:
        with os.fdopen(descriptor, "w") as handle:
            json.dump(config, handle, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


def main(argv):
    if argv[1:] not in ([], ["--apply"]):
        print(USAGE, file=sys.stderr)
        return 2
    apply = argv[1:] == ["--apply"]
    reader = load_reader()
    secrets = reader.secrets_path()
    mcp = reader.mcp_path()
    staged = os.path.join(os.path.expanduser("~"), ".config", "nvim", "mcp.json")

    if os.path.exists(staged):
        print("%s exists, so this is an rdev box and %s is the installer's copy of it; nothing moved"
              % (staged, mcp))
        return 0
    if not os.path.exists(mcp):
        print("%s does not exist; nothing to move" % mcp)
        return 0
    try:
        with open(mcp) as handle:
            config = json.load(handle)
    except OSError as error:
        print("%s cannot be read: %s" % (mcp, error.strerror), file=sys.stderr)
        return 1
    except ValueError:
        print("%s is not valid JSON; nothing moved" % mcp, file=sys.stderr)
        return 1

    moves = []
    unwritable = []
    for name, server in MOVES:
        block = env_block(config, server)
        if block is None or name not in block or block[name] == "":
            print("%s: not in %s (mcpServers.%s.env)" % (name, mcp, server))
            continue
        current, refused = reader.from_secrets(name, secrets)
        if current is not None or refused:
            print("%s: %s already sets it, so the copy in %s was left in place" % (name, secrets, mcp))
            continue
        if not writable(reader, block[name]):
            unwritable.append(name)
            continue
        moves.append((name, server, block[name]))

    if unwritable:
        for name in unwritable:
            print('%s: its value in %s cannot be written as export %s="<value>"; nothing moved'
                  % (name, mcp, name), file=sys.stderr)
        return 1
    if not moves:
        return 0
    if not apply:
        for name, server, _value in moves:
            print("%s: would move from %s (mcpServers.%s.env) to %s" % (name, mcp, server, secrets))
        print("dry run: nothing changed. Run again with --apply to move %d token(s)." % len(moves))
        return 0

    append_lines(secrets, moves)
    moved = []
    failed = False
    for name, server, value in moves:
        if reader.from_secrets(name, secrets)[0] != value:
            print("%s: the line written to %s did not read back, so %s still holds it"
                  % (name, secrets, mcp), file=sys.stderr)
            failed = True
            continue
        del config["mcpServers"][server]["env"][name]
        moved.append(name)
    if moved:
        replace_json(mcp, config)
    for name in moved:
        print("%s: moved to %s and removed from %s" % (name, secrets, mcp))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
