#!/usr/bin/env python3

import json
import os
import sys
import tempfile

OWNED_TOP = ("model", "advisorModel")
OWNED_ENV = ("CLAUDE_CODE_SUBAGENT_MODEL",)


def read_json(path):
    with open(path) as handle:
        loaded = json.load(handle)
    if not isinstance(loaded, dict):
        raise ValueError("%s is not a JSON object" % path)
    return loaded


def merged(source, dest):
    result = json.loads(json.dumps(dest))
    for key in OWNED_TOP:
        if key in source:
            result[key] = source[key]
        else:
            result.pop(key, None)
    source_env = source.get("env") or {}
    env = dict(result.get("env") or {})
    for key in OWNED_ENV:
        if key in source_env:
            env[key] = source_env[key]
        else:
            env.pop(key, None)
    if env:
        result["env"] = env
    else:
        result.pop("env", None)
    return result


def write_atomic(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    handle_fd, tmp = tempfile.mkstemp(dir=directory)
    with os.fdopen(handle_fd, "w") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")
    if os.path.exists(path):
        os.chmod(tmp, os.stat(path).st_mode & 0o777)
    os.replace(tmp, path)


def main(argv):
    if len(argv) != 3:
        print("usage: merge-claude-settings.py <source settings.json> <dest settings.json>")
        return 2
    source_path, dest_path = argv[1], argv[2]
    if os.path.islink(dest_path):
        print("refused: %s is a symlink, so its owner is not this merge" % dest_path)
        return 1
    try:
        source = read_json(source_path)
    except (OSError, ValueError) as exc:
        print("refused: cannot read %s: %s" % (source_path, exc))
        return 1
    if os.path.exists(dest_path):
        try:
            dest = read_json(dest_path)
        except (OSError, ValueError) as exc:
            print("refused: %s is not valid JSON, left untouched: %s" % (dest_path, exc))
            return 1
    else:
        dest = {}
    result = merged(source, dest)
    if result == dest:
        print("unchanged")
        return 0
    write_atomic(dest_path, result)
    owned = [k for k in OWNED_TOP if k in result]
    owned += ["env.%s" % k for k in OWNED_ENV if k in (result.get("env") or {})]
    print("set: %s" % (", ".join(owned) or "nothing (owned keys removed)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
