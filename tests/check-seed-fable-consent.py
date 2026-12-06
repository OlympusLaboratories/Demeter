#!/usr/bin/env python3
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SCRIPT = os.path.join(REPO, "lib", "seed-fable-consent.py")
INSTALLER = os.path.join(REPO, "install.sh")
ORG = "00000000-1111-2222-3333-444444444444"
ACCOUNT = "55555555-6666-7777-8888-999999999999"

RULES = """lib/seed-fable-consent.py records the user's Fable usage consent in
~/.claude.json, the way Claude Code's own consent dialog records it, so no
machine needs a manual step. Every case runs against planted files in a
scratch directory, never the real ~/.claude.json:

  a missing file           is never created: Claude Code has not run there
  flags that need no       write nothing: the cached tengu_saffron_lattice
  consent                  must ask for consent before a key is added
  consent required, absent adds <org> and <org>:r<round>, plus the :2 forms
                           only when the cached flags can make them apply
  no organization          falls back to acct:<accountUuid>, as Claude does
  every other key          survives, non-ASCII included, and the trailing
                           newline matches the original file
  the file mode            is 600 after the write
  a present key            is never changed, whatever its value
  a second run             reports already recorded and leaves the bytes
  malformed JSON           is refused with exit 1 and left untouched
  a consent field that is  is refused with exit 1 and left untouched
  no object
  a symlink                is refused with exit 1
  a held lock              (Claude Code's ~/.claude.json.lock directory)
                           exits 2, leaves the file and that directory alone
  a write that races       exits 2, leaves the file alone and no temp file
  every outcome            leaves no lock directory and no temp file of ours
  the org it records for   is named in the output

The hook and the seeder agree, for every discovered hooks profile and for
each planted shape: notify.py's fable_consent_missing() is true before a
seed and false after it when consent is required with consentRound 3, with
no consentRound, with the :2 forms, and with only an accountUuid (the acct:
fallback). It is false before and after, and the seed leaves the bytes
unchanged, when the flags need no consent, when Fable billing is off, and
when the account carries no ids.

And the installer wires it: install.sh runs the seeder behind
should_skip "fable-consent" "$machine", sends a nonzero exit to fail_step
with a retry command, and SKIP_LIST carries no fable-consent entry, because
the user asked for every machine."""


def load_seeder():
    spec = importlib.util.spec_from_file_location("seed_fable_consent", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.LOCK_WAIT = 0
    return module


def config(lattice=None, account=None, **extra):
    body = {
        "numStartups": 6,
        "oauthAccount": account if account is not None else {
            "organizationUuid": ORG, "accountUuid": ACCOUNT,
            "organizationName": "Café ✓ Org", "organizationType": "claude_max"},
        "cachedGrowthBookFeatures": {
            "tengu_saffron_lattice": lattice if lattice is not None else {
                "enabled": True, "overageConsentRequired": True, "consentRound": 3},
            "tengu_magical_clock": [],
            "tengu_hazy_horizon": False,
        },
        "projects": {"/tmp/x": {"allowedTools": []}},
        "score": 11.712707182320441,
    }
    body.update(extra)
    return body


def plant(directory, value, mode=0o600):
    path = os.path.join(directory, ".claude.json")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False))
    os.chmod(path, mode)
    return path


def text_of(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def clean(directory):
    left = sorted(name for name in os.listdir(directory) if name != ".claude.json")
    return left


def check(failures, label, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", label, (" -- " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(label)


def cases(failures, seeder, root):
    def fresh(name):
        directory = os.path.join(root, name)
        os.makedirs(directory)
        return directory

    directory = fresh("absent")
    path = os.path.join(directory, ".claude.json")
    code, out = seeder.seed(path)
    check(failures, "a missing file is never created",
          code == 0 and not os.path.lexists(path) and "nothing to seed" in out and clean(directory) == [], out)

    directory = fresh("not-required")
    path = plant(directory, config(lattice={"enabled": False}))
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "flags that turn Fable billing off write nothing",
          code == 0 and text_of(path) == before and "Café ✓ Org (claude_max)" in out, out)

    directory = fresh("no-consent-needed")
    path = plant(directory, config(lattice={"enabled": True}))
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "flags that require no consent write nothing", code == 0 and text_of(path) == before, out)

    directory = fresh("required")
    original = config()
    path = plant(directory, original, mode=0o644)
    code, out = seeder.seed(path)
    after = json.loads(text_of(path))
    check(failures, "required consent adds <org> and <org>:r<round>",
          code == 0 and after.get(seeder.FIELD) == {ORG: True, ORG + ":r3": True}, out + " " + text_of(path))
    check(failures, "every other key survives",
          dict((k, v) for k, v in after.items() if k != seeder.FIELD) == original, text_of(path))
    check(failures, "non-ASCII is written as itself", "Café ✓ Org" in text_of(path) and "\\u" not in text_of(path))
    check(failures, "no trailing newline is added", not text_of(path).endswith("\n"))
    check(failures, "the file is mode 600 after the write",
          stat.S_IMODE(os.stat(path).st_mode) == 0o600, oct(stat.S_IMODE(os.stat(path).st_mode)))
    check(failures, "the output names the org it recorded for", "Café ✓ Org (claude_max)" in out, out)
    check(failures, "no lock directory or temp file is left", clean(directory) == [], ",".join(clean(directory)))
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "a second run reports already recorded and leaves the bytes",
          code == 0 and "already recorded" in out and text_of(path) == before, out)

    directory = fresh("trailing-newline")
    path = plant(directory, json.dumps(config(), indent=2) + "\n")
    seeder.seed(path)
    check(failures, "a trailing newline is kept", text_of(path).endswith("}\n"))

    directory = fresh("no-round")
    path = plant(directory, config(lattice={"enabled": True, "planLimitsEndDate": "2027-01-01"}))
    seeder.seed(path)
    check(failures, "no consent round adds the bare <org> key only",
          json.loads(text_of(path)).get(seeder.FIELD) == {ORG: True}, text_of(path))

    directory = fresh("two")
    value = config()
    value["cachedGrowthBookFeatures"].update({"tengu_hazy_horizon": True, "tengu_magical_clock": ["x"]})
    path = plant(directory, value)
    seeder.seed(path)
    check(failures, "the :2 forms are added when the cached flags can make them apply",
          json.loads(text_of(path)).get(seeder.FIELD) == {
              ORG: True, ORG + ":r3": True, ORG + ":2": True, ORG + ":2:r3": True}, text_of(path))

    directory = fresh("account")
    path = plant(directory, config(account={"accountUuid": ACCOUNT}))
    seeder.seed(path)
    check(failures, "no organization falls back to acct:<accountUuid>",
          json.loads(text_of(path)).get(seeder.FIELD) == {
              "acct:" + ACCOUNT: True, "acct:" + ACCOUNT + ":r3": True}, text_of(path))

    directory = fresh("signed-out")
    path = plant(directory, config(account={}))
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "no signed-in account writes nothing", code == 0 and text_of(path) == before, out)

    directory = fresh("present")
    path = plant(directory, config(fableOverageConsentV2={ORG + ":r3": False, "other": True}))
    seeder.seed(path)
    check(failures, "a present key is never changed",
          json.loads(text_of(path)).get(seeder.FIELD) == {ORG + ":r3": False, "other": True, ORG: True},
          text_of(path))

    directory = fresh("malformed")
    path = plant(directory, "{bad")
    code, out = seeder.seed(path)
    check(failures, "malformed JSON is refused and left untouched",
          code == 1 and text_of(path) == "{bad" and clean(directory) == [], out)

    directory = fresh("odd-field")
    path = plant(directory, config(fableOverageConsentV2=["x"]))
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "a consent field that is no object is refused and left untouched",
          code == 1 and text_of(path) == before, out)

    directory = fresh("symlink")
    target = plant(directory, config())
    link = os.path.join(directory, "linked.json")
    os.symlink(target, link)
    before = text_of(target)
    code, out = seeder.seed(link)
    check(failures, "a symlink is refused", code == 1 and text_of(target) == before, out)

    directory = fresh("locked")
    path = plant(directory, config())
    os.mkdir(path + ".lock")
    held = os.stat(path + ".lock").st_ino
    before = text_of(path)
    code, out = seeder.seed(path)
    check(failures, "a held lock exits 2 and leaves the file and the lock alone",
          code == 2 and text_of(path) == before and os.path.isdir(path + ".lock")
          and os.stat(path + ".lock").st_ino == held, out)

    directory = fresh("raced")
    path = plant(directory, config())
    before = text_of(path)
    real = seeder.identity
    calls = []

    def moving(target):
        calls.append(target)
        value = real(target)
        return value if len(calls) == 1 else value[:1] + (value[1] + 1,) + value[2:]

    seeder.identity = moving
    try:
        code, out = seeder.seed(path)
    finally:
        seeder.identity = real
    check(failures, "a write that races exits 2 and leaves the file and no temp file",
          code == 2 and text_of(path) == before and clean(directory) == [], out + " " + ",".join(clean(directory)))

    directory = fresh("cli")
    path = plant(directory, config())
    done = subprocess.run([sys.executable, SCRIPT, path], capture_output=True, text=True)
    check(failures, "the command line prints the outcome and exits 0",
          done.returncode == 0 and done.stdout.startswith("recorded for"), done.stdout + done.stderr)
    done = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True)
    check(failures, "the command line refuses a missing argument", done.returncode == 1, done.stderr)


def agreement(failures, seeder, root):
    two = config()
    two["cachedGrowthBookFeatures"].update({"tengu_hazy_horizon": True, "tengu_magical_clock": ["x"]})
    shapes = (
        ("consent required, round 3", config(), True),
        ("consent required, no consent round",
         config(lattice={"enabled": True, "overageConsentRequired": True}), True),
        ("consent required, :2 forms", two, True),
        ("no organization, acct: fallback", config(account={"accountUuid": ACCOUNT}), True),
        ("flags need no consent", config(lattice={"enabled": True, "overageConsentRequired": False}), False),
        ("Fable billing off", config(lattice={"enabled": False}), False),
        ("no account ids", config(account={}), False),
    )
    profiles = discover("hooks")
    check(failures, "a hooks profile is discovered", bool(profiles), vacuous("hooks"))
    for profile in profiles:
        path = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
        spec = importlib.util.spec_from_file_location("consent_" + profile, path)
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        for index, (shape, value, needed) in enumerate(shapes):
            directory = os.path.join(root, "agree-%s-%d" % (profile, index))
            os.makedirs(directory)
            target = plant(directory, value)
            planted = text_of(target)
            before = hook.fable_consent_missing(json.loads(planted))
            seeder.seed(target)
            after = hook.fable_consent_missing(json.loads(text_of(target)))
            check(failures, "%s, %s: notify.py sees missing=%s before a seed, missing=False after%s"
                  % (profile, shape, needed, "" if needed else ", bytes unchanged"),
                  before is needed and after is False and (needed or text_of(target) == planted),
                  "before=%r after=%r changed=%r" % (before, after, text_of(target) != planted))


def wiring(failures):
    text = text_of(INSTALLER)
    step = re.search(
        r'if ! should_skip "fable-consent" "\$machine".*?\n  fi\n', text, re.DOTALL)
    check(failures, "install.sh gates the step on should_skip \"fable-consent\" \"$machine\"", bool(step))
    body = step.group(0) if step else ""
    check(failures, "install.sh runs lib/seed-fable-consent.py on $home/.claude.json",
          'lib/seed-fable-consent.py" "$home/.claude.json"' in body)
    check(failures, "install.sh sends a nonzero exit to fail_step with a retry command",
          re.search(r"else\s+fail_step \"[^\n]*Retry with: \$\(shell_command", body) is not None)
    skip_list = re.search(r"^SKIP_LIST=\((.*?)^\)", text, re.DOTALL | re.MULTILINE)
    check(failures, "SKIP_LIST carries no fable-consent entry by default",
          bool(skip_list) and "fable-consent" not in skip_list.group(1))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        return 0
    failures = []
    seeder = load_seeder()
    with tempfile.TemporaryDirectory() as root:
        cases(failures, seeder, root)
        agreement(failures, seeder, root)
    wiring(failures)
    if failures:
        print("FAILED: %d check(s)" % len(failures))
        return 1
    print("ok: seed-fable-consent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
