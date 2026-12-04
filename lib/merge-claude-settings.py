#!/usr/bin/env python3

import json
import os
import sys
import tempfile

OWNED_TOP = ("model", "advisorModel")
OWNED_ENV = ("CLAUDE_CODE_SUBAGENT_MODEL", "CLAUDE_CODE_SUBAGENT_EFFORT")
OWNED_MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-haiku-5-5")
OWNED_MODEL_SETTING = "effortLevel"


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        loaded = json.load(handle)
    if not isinstance(loaded, dict):
        raise ValueError("%s is not a JSON object" % path)
    if not isinstance(loaded.get("env", {}), dict):
        raise ValueError("%s has an env that is not a JSON object" % path)
    model_settings = loaded.get("modelSettings", {})
    if not isinstance(model_settings, dict) or not all(isinstance(v, dict) for v in model_settings.values()):
        raise ValueError("%s has a modelSettings that is not an object of objects" % path)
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
    model_settings = result.get("modelSettings") or {}
    source_models = source.get("modelSettings") or {}
    for model in OWNED_MODELS:
        entry = source_models.get(model) or {}
        settings = dict(model_settings.get(model) or {})
        if OWNED_MODEL_SETTING in entry:
            settings[OWNED_MODEL_SETTING] = entry[OWNED_MODEL_SETTING]
        else:
            settings.pop(OWNED_MODEL_SETTING, None)
        if settings:
            model_settings[model] = settings
        else:
            model_settings.pop(model, None)
    if model_settings:
        result["modelSettings"] = model_settings
    else:
        result.pop("modelSettings", None)
    return result


def write_atomic(path, data, expected):
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    handle_fd, tmp = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(handle_fd, "w") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        if os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o777)
        if identity(path) != expected:
            raise RuntimeError("%s changed while it was being merged" % path)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    directory_fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def identity(path):
    try:
        info = os.stat(path)
    except FileNotFoundError:
        return None
    return (info.st_ino, info.st_mtime_ns, info.st_size)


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
    expected = identity(dest_path)
    if expected is not None:
        try:
            dest = read_json(dest_path)
        except (OSError, ValueError) as exc:
            print("refused: %s is not a valid settings object, left untouched: %s" % (dest_path, exc))
            return 1
    else:
        dest = {}
    result = merged(source, dest)
    if result == dest:
        print("unchanged")
        return 0
    try:
        write_atomic(dest_path, result, expected)
    except (OSError, RuntimeError) as exc:
        print("refused: %s left untouched: %s" % (dest_path, exc))
        return 1
    owned = [k for k in OWNED_TOP if k in result]
    owned += ["env.%s" % k for k in OWNED_ENV if k in (result.get("env") or {})]
    owned += ["modelSettings.%s.%s" % (m, OWNED_MODEL_SETTING) for m in OWNED_MODELS
              if OWNED_MODEL_SETTING in (result.get("modelSettings") or {}).get(m, {})]
    print("set: %s" % (", ".join(owned) or "nothing (owned keys removed)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
