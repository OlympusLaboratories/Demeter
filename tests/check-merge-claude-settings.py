#!/usr/bin/env python3
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import names

SCRIPT = os.path.join(REPO, "lib", "merge-claude-settings.py")

RULES = """lib/merge-claude-settings.py merges Demeter's model keys into a
settings.json another repository owns, which is the Pi's, owned by Gaia.

It owns exactly model, advisorModel, env.CLAUDE_CODE_SUBAGENT_MODEL,
env.CLAUDE_CODE_SUBAGENT_EFFORT, and modelSettings.<model>.effortLevel for
claude-opus-5-5, claude-sonnet-5-5, claude-fable-5-2 and claude-haiku-5-5:

  a merge                  sets the owned keys and keeps every other key,
                           including other env entries
  a second run             prints unchanged and leaves the bytes alone
  a missing destination    is created with only the owned keys
  a key the source drops   is removed from the destination
  modelSettings            sets effortLevel per owned model, and keeps every
                           other field and every other model; a model outside
                           the four is never copied from the source
  an owned model the       loses only its effortLevel in the destination, and
  source drops             an entry left empty is removed; so does every owned
                           model when the source has no modelSettings
  the file mode            survives the rewrite
  invalid JSON             is refused with exit 1 and left untouched
  an env that is no object is refused with exit 1, in the source or the
                           destination, and the destination is left untouched
  a modelSettings that is  is refused with exit 1 and left untouched
  no object of objects
  non-ASCII text           is written as itself, not as escapes
  a concurrent writer      changing the file mid-merge makes the merge refuse,
                           keep that writer's bytes and leave no temp file
  a symlinked destination  is refused with exit 1, because a symlink means
                           the file has another owner

And the installer's source resolves: every profile that ships no
settings.json and reaches skills/ through a symlink, which is the shape the
installer merges into, leads to a profile whose settings.json carries every
owned key, with at least one modelSettings effortLevel. Finding no such
profile is an error, so the check cannot pass vacuously.

And the advisor cannot drift between machines: every profile that ships a
settings.json names the same non-empty advisorModel, and merging each
merge-target profile's resolved source into a scratch destination lands
exactly that value, so the Pi runs the advisor every other machine runs."""

GAIA = {
    "permissions": {"defaultMode": "bypassPermissions"},
    "env": {"KEEP_ME": "1"},
    "modelSettings": {"claude-opus-5-5": {"effortLevel": "low", "other": 1}, "gaia-model": {"effortLevel": "max"}},
    "hooks": {"PreToolUse": [{"matcher": "Artifact", "hooks": [{"type": "command", "command": "x"}]}]},
}
SOURCE = {
    "model": "sonnet",
    "advisorModel": "opus",
    "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_EFFORT": "high", "NOT_OWNED": "x"},
    "modelSettings": {"claude-opus-5-5": {"effortLevel": "high", "unowned": 2}, "claude-sonnet-5-5": {"effortLevel": "high"},
                      "unlisted-model": {"effortLevel": "low"}},
    "theme": "dark",
}


def write(path, data):
    with open(path, "w") as handle:
        if isinstance(data, str):
            handle.write(data)
        else:
            json.dump(data, handle)


def read(path):
    with open(path) as handle:
        return handle.read()


def run(source, dest):
    done = subprocess.run([sys.executable, SCRIPT, source, dest], capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


def check(failures, label, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", label, (" -- " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(label)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        return 0

    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        source = os.path.join(tmp, "source.json")
        write(source, SOURCE)

        dest = os.path.join(tmp, "settings.json")
        write(dest, GAIA)
        os.chmod(dest, 0o640)
        code, out = run(source, dest)
        merged = json.loads(read(dest))
        check(failures, "merge exits 0", code == 0, out)
        check(failures, "owned keys set",
              merged.get("model") == "sonnet" and merged.get("advisorModel") == "opus"
              and merged["env"].get("CLAUDE_CODE_SUBAGENT_MODEL") == "opus"
              and merged["env"].get("CLAUDE_CODE_SUBAGENT_EFFORT") == "high", json.dumps(merged))
        check(failures, "modelSettings effortLevel set, other fields and models kept",
              merged["modelSettings"] == {
                  "claude-opus-5-5": {"effortLevel": "high", "other": 1},
                  "gaia-model": {"effortLevel": "max"},
                  "claude-sonnet-5-5": {"effortLevel": "high"}}, json.dumps(merged))
        check(failures, "foreign keys kept",
              merged["permissions"] == GAIA["permissions"] and merged["hooks"] == GAIA["hooks"]
              and merged["env"].get("KEEP_ME") == "1", json.dumps(merged))
        check(failures, "unowned source keys not copied",
              "theme" not in merged and "NOT_OWNED" not in merged["env"], json.dumps(merged))
        check(failures, "file mode kept", stat.S_IMODE(os.stat(dest).st_mode) == 0o640,
              oct(stat.S_IMODE(os.stat(dest).st_mode)))

        before = read(dest)
        code, out = run(source, dest)
        check(failures, "second run is unchanged", code == 0 and out == "unchanged" and read(dest) == before, out)

        fresh = os.path.join(tmp, "fresh", "settings.json")
        code, out = run(source, fresh)
        check(failures, "missing destination created",
              code == 0 and json.loads(read(fresh)) == {
                  "model": "sonnet", "advisorModel": "opus",
                  "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_EFFORT": "high"},
                  "modelSettings": {"claude-opus-5-5": {"effortLevel": "high"},
                                    "claude-sonnet-5-5": {"effortLevel": "high"}}}, out)

        bare = os.path.join(tmp, "bare.json")
        write(bare, {"cleanupPeriodDays": 1})
        code, out = run(bare, dest)
        dropped = json.loads(read(dest))
        check(failures, "dropped keys removed",
              code == 0 and "model" not in dropped and "advisorModel" not in dropped
              and dropped["env"] == {"KEEP_ME": "1"}, json.dumps(dropped))
        check(failures, "no source modelSettings drops every owned effortLevel",
              dropped["modelSettings"] == {
                  "claude-opus-5-5": {"other": 1}, "gaia-model": {"effortLevel": "max"}}, json.dumps(dropped))

        run(source, dest)
        partial = os.path.join(tmp, "partial.json")
        write(partial, {"modelSettings": {"claude-opus-5-5": {"effortLevel": "high"}}})
        code, out = run(partial, dest)
        check(failures, "a model the source drops loses only its effortLevel",
              code == 0 and json.loads(read(dest))["modelSettings"] == {
                  "claude-opus-5-5": {"effortLevel": "high", "other": 1},
                  "gaia-model": {"effortLevel": "max"}}, read(dest))

        lone = os.path.join(tmp, "lone.json")
        write(lone, {"model": "opus", "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "opus"}})
        code, out = run(bare, lone)
        check(failures, "an emptied env is removed", code == 0 and json.loads(read(lone)) == {}, read(lone))

        broken = os.path.join(tmp, "broken.json")
        write(broken, "{bad")
        code, out = run(source, broken)
        check(failures, "invalid JSON refused and untouched", code == 1 and read(broken) == "{bad", out)

        odd_env = os.path.join(tmp, "odd_env.json")
        write(odd_env, '{"env": "x"}')
        code, out = run(source, odd_env)
        check(failures, "destination env that is no object refused",
              code == 1 and read(odd_env) == '{"env": "x"}', out)
        before = read(dest)
        code, out = run(odd_env, dest)
        check(failures, "source env that is no object refused",
              code == 1 and read(dest) == before, out)

        odd_models = os.path.join(tmp, "odd_models.json")
        write(odd_models, '{"modelSettings": {"m": "x"}}')
        code, out = run(source, odd_models)
        check(failures, "modelSettings that is no object of objects refused",
              code == 1 and read(odd_models) == '{"modelSettings": {"m": "x"}}', out)

        wide = os.path.join(tmp, "wide.json")
        write(wide, {"name": "café ✓"})
        code, out = run(source, wide)
        check(failures, "non-ASCII text kept as itself",
              code == 0 and "café ✓" in read(wide) and "\\u" not in read(wide), read(wide))

        spec = importlib.util.spec_from_file_location("merge_claude_settings", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        raced_dir = os.path.join(tmp, "raced")
        os.makedirs(raced_dir)
        raced = os.path.join(raced_dir, "settings.json")
        write(raced, GAIA)
        expected = module.identity(raced)
        write(raced, '{"other": "writer", "padding": true}')
        try:
            module.write_atomic(raced, {"model": "sonnet"}, expected)
            refused = False
        except RuntimeError:
            refused = True
        check(failures, "a concurrent writer is not overwritten",
              refused and json.loads(read(raced)) == {"other": "writer", "padding": True}
              and os.listdir(raced_dir) == ["settings.json"], ",".join(os.listdir(raced_dir)))

        link = os.path.join(tmp, "link.json")
        os.symlink(dest, link)
        before = read(dest)
        code, out = run(source, link)
        check(failures, "symlink refused", code == 1 and os.path.islink(link) and read(dest) == before, out)

    shipped = {}
    for name in names():
        path = os.path.join(REPO, "profiles", name, ".claude", "settings.json")
        if os.path.isfile(path):
            try:
                shipped[name] = json.loads(read(path)).get("advisorModel")
            except (OSError, ValueError, AttributeError):
                shipped[name] = None
    advisors = set(shipped.values())
    advisor = advisors.pop() if len(advisors) == 1 else None
    check(failures, "every shipped settings.json names one advisorModel",
          bool(shipped) and bool(advisor), json.dumps(shipped))

    merged_into = [
        name for name in names()
        if os.path.islink(os.path.join(REPO, "profiles", name, ".claude", "skills"))
        and not os.path.exists(os.path.join(REPO, "profiles", name, ".claude", "settings.json"))
    ]
    check(failures, "a merge-target profile exists", bool(merged_into), "none found under profiles/")
    for name in merged_into:
        claude = os.path.join(REPO, "profiles", name, ".claude")
        resolved = os.path.join(os.path.realpath(os.path.join(claude, "skills", "..")), "settings.json")
        try:
            home = json.loads(read(resolved))
        except (OSError, ValueError) as exc:
            home = {}
            check(failures, "%s: installer source readable" % name, False, "%s: %s" % (resolved, exc))
        check(failures, "%s: installer source carries all owned keys" % name,
              "model" in home and "advisorModel" in home
              and "CLAUDE_CODE_SUBAGENT_MODEL" in (home.get("env") or {})
              and "CLAUDE_CODE_SUBAGENT_EFFORT" in (home.get("env") or {})
              and any("effortLevel" in v for v in (home.get("modelSettings") or {}).values()), resolved)
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "settings.json")
            write(target, GAIA)
            code, out = run(resolved, target)
            landed = json.loads(read(target)).get("advisorModel") if code == 0 else None
        check(failures, "%s: the merge lands the shipped advisorModel" % name,
              bool(advisor) and landed == advisor, "%s -> %r, shipped %r" % (out, landed, advisor))

    if failures:
        print("FAILED: %d check(s)" % len(failures))
        return 1
    print("ok: merge-claude-settings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
