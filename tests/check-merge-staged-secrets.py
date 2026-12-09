#!/usr/bin/env python3
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SCRIPT = os.path.join(REPO, "lib", "merge-staged-secrets.py")
INSTALLER = os.path.join(REPO, "install.sh")
READER = "forge-token.py"
PLANTED = ("planted-a-new", "planted-b-new", "planted-a-old", "planted-other", "planted-first",
           "planted-bad", "planted-hand")
UNSET = ("GITHUB_PERSONAL_ACCESS_TOKEN", "GITLAB_PERSONAL_ACCESS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")

RULES = """lib/merge-staged-secrets.py merges rdev's staged secrets file into ~/.secrets
by name, so a line written into ~/.secrets by hand survives the installer and a
rotated staged token still reaches ~/.secrets on every run. Every case runs
against planted files in a scratch HOME, never the real ~/.secrets:

  a missing ~/.secrets      is created from the staged assignments at mode 600;
                            a staged line that is not an assignment (a comment,
                            a blank, an alias, a source) is never copied
  an unrelated line         (another name, a comment, a blank, a $(...) value
                            for a name the staged file does not set) keeps its
                            bytes and its position
  a name both files set     is replaced in place, at its first line, and every
                            later line setting that name is dropped
  a name only staged        is appended, on a fresh line when ~/.secrets did
                            not end in a newline
  a name staged twice       takes the last staged line, as forge-token.py reads
  a second run              changes no byte and reports unchanged
  a looser mode             is set to 600, with and without a content change
  a staged line the reader  ($, a backtick, a backslash, an unclosed quote that
  would refuse              opens a multi-line value) exits 1, writes nothing,
                            and never runs the value
  a ~/.secrets line that    sets a staged name in such a form exits 1 and
  cannot be replaced        writes nothing
  a symlinked ~/.secrets    exits 1 and leaves the link and its target alone
  no staged file            exits 0 and creates nothing
  no planted value          appears in stdout or stderr on any path

After a merge, every discovered profile's own forge-token.py reads the staged
value for each staged name, so the merge and the reader agree.

And the installer wires it: the step-10 block, lifted out of install.sh and
run under set -e with stubbed output, merges rather than copies, sends a
refusal and a missing python3 to fail_step with no abort, quotes the retry
command, and does nothing when the staged file is absent."""


def check(failures, label, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", label, (" -- " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(label)


class Home:
    def __init__(self, root, name):
        self.home = os.path.join(root, name)
        os.makedirs(os.path.join(self.home, ".config", "nvim"))
        self.staged = os.path.join(self.home, ".config", "nvim", ".secrets")
        self.target = os.path.join(self.home, ".secrets")

    def plant(self, path, text, mode=0o600):
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        os.chmod(path, mode)

    def read(self, path=None):
        path = path or self.target
        if not os.path.lexists(path):
            return None
        with open(path, "rb") as handle:
            return handle.read()

    def mode(self):
        return stat.S_IMODE(os.stat(self.target).st_mode)

    def strays(self):
        return sorted(name for name in os.listdir(self.home) if name not in (".config", ".secrets"))


def run(outputs, home):
    done = subprocess.run([sys.executable, SCRIPT, home.staged, home.target], capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=60)
    outputs.append(done.stdout + done.stderr)
    return done.returncode, done.stdout


def cases(failures, outputs, root):
    count = iter(range(1000))

    def fresh():
        return Home(root, "home-%d" % next(count))

    home = fresh()
    home.plant(home.staged, '# rdev tokens\nexport A="planted-a-new"\n\nalias ll=ls\nsource /dev/null\nB=\'planted-b-new\'\n')
    code, out = run(outputs, home)
    check(failures, "a missing ~/.secrets is created from the staged assignments alone, at 600",
          code == 0 and home.read() == b'export A="planted-a-new"\nB=\'planted-b-new\'\n'
          and home.mode() == 0o600 and home.strays() == [], out)
    before = home.read()
    code, out = run(outputs, home)
    check(failures, "a second run changes no byte and reports unchanged",
          code == 0 and home.read() == before and out.strip() == "unchanged", out)

    home = fresh()
    home.plant(home.staged, 'export A="planted-a-new"\nexport B="planted-b-new"\n')
    home.plant(home.target, '# mine\nexport OTHER="planted-other"\nexport A=planted-a-old\n\n'
               'export ZED="$(date)"\nexport A=\'planted-a-old\'\nexport HAND=planted-hand', mode=0o644)
    code, out = run(outputs, home)
    check(failures, "unrelated lines keep their bytes and order, a shared name is replaced in place "
          "and deduplicated, a new name is appended on a fresh line",
          code == 0 and home.read() == (b'# mine\nexport OTHER="planted-other"\nexport A="planted-a-new"\n\n'
                                        b'export ZED="$(date)"\nexport HAND=planted-hand\n'
                                        b'export B="planted-b-new"\n'), out)
    check(failures, "a looser mode is set to 600 with a content change", home.mode() == 0o600)
    before = home.read()
    code, out = run(outputs, home)
    check(failures, "the merged file is a fixed point", code == 0 and home.read() == before, out)

    home = fresh()
    home.plant(home.staged, 'export A="planted-a-new"\n')
    home.plant(home.target, 'export A="planted-a-new"\n', mode=0o644)
    code, out = run(outputs, home)
    check(failures, "a looser mode is set to 600 when the bytes already match",
          code == 0 and home.mode() == 0o600 and home.read() == b'export A="planted-a-new"\n', out)

    home = fresh()
    home.plant(home.staged, 'export A="planted-first"\nexport A="planted-a-new"\r\n')
    home.plant(home.target, 'export A=planted-a-old\r\nexport OTHER=planted-other\r\n')
    code, out = run(outputs, home)
    check(failures, "a name staged twice takes the last staged line, and each line keeps its own ending",
          code == 0 and home.read() == b'export A="planted-a-new"\r\nexport OTHER=planted-other\r\n', out)

    home = fresh()
    home.plant(home.staged, 'export A="planted-a-new"\n')
    home.plant(home.target, 'export OTHER=planted-other\nexport A=planted-a-old')
    code, out = run(outputs, home)
    check(failures, "a replaced last line keeps having no newline",
          code == 0 and home.read() == b'export OTHER=planted-other\nexport A="planted-a-new"', out)

    marker = os.path.join(root, "ran")
    refused = (
        ("a $(...) value", 'export A="planted-bad$(touch %s)"\n' % marker),
        ("a backtick value", "export A=`touch %s`\n" % marker),
        ("a backslash value", 'export A="planted-bad\\n"\n'),
        ("an unclosed quote opening a multi-line value", 'export A="planted-bad\nrest"\n'),
        ("a trailing comment", 'export A="planted-bad" # note\n'),
    )
    for label, staged in refused:
        home = fresh()
        home.plant(home.staged, 'export B="planted-b-new"\n' + staged)
        home.plant(home.target, "export HAND=planted-hand\n", mode=0o644)
        code, out = run(outputs, home)
        check(failures, "a staged line with %s exits 1 and writes nothing" % label,
              code == 1 and home.read() == b"export HAND=planted-hand\n" and home.mode() == 0o644
              and home.strays() == [] and "sets A " in out, out)
    check(failures, "a refused value is never run", not os.path.exists(marker))

    home = fresh()
    home.plant(home.staged, 'export A="planted-bad$(touch %s)"\n' % marker)
    code, out = run(outputs, home)
    check(failures, "a refusal with no ~/.secrets creates none", code == 1 and home.read() is None, out)

    home = fresh()
    home.plant(home.staged, 'export A="planted-a-new"\n')
    home.plant(home.target, 'export A="planted-a-old\nstill-old"\n')
    code, out = run(outputs, home)
    check(failures, "a ~/.secrets line for a staged name that cannot be replaced exits 1 and writes nothing",
          code == 1 and home.read() == b'export A="planted-a-old\nstill-old"\n', out)

    home = fresh()
    real = os.path.join(root, "real-secrets")
    with open(real, "w") as handle:
        handle.write("export HAND=planted-hand\n")
    os.symlink(real, home.target)
    home.plant(home.staged, 'export A="planted-a-new"\n')
    code, out = run(outputs, home)
    check(failures, "a symlinked ~/.secrets exits 1 and leaves the link and its target alone",
          code == 1 and os.path.islink(home.target) and home.read(real) == b"export HAND=planted-hand\n", out)

    home = fresh()
    code, out = run(outputs, home)
    check(failures, "no staged file exits 0 and creates nothing", code == 0 and home.read() is None, out)


def agreement(failures, outputs, root):
    profiles = discover("scripts")
    if not profiles:
        check(failures, vacuous("scripts"), False)
    home = Home(root, "agreement")
    home.plant(home.staged, 'export A="planted-a-new"\nB=\'planted-b-new\'\n')
    home.plant(home.target, "export A=planted-a-old\nexport HAND=planted-hand\n")
    code, out = run(outputs, home)
    environment = {key: value for key, value in os.environ.items() if key not in UNSET}
    environment["HOME"] = home.home
    for profile in profiles:
        reader = os.path.join(REPO, "profiles", profile, ".claude", "scripts", READER)
        values = [subprocess.run([sys.executable, reader, name], env=environment, capture_output=True,
                                 text=True, timeout=60).stdout for name in ("A", "B", "HAND")]
        check(failures, "%s's %s reads every staged value after a merge, and the hand line still" % (profile, READER),
              code == 0 and values == ["planted-a-new", "planted-b-new", "planted-hand"], out)


DRIVER = """set -euo pipefail
REPO_DIR=%(repo)s
home=%(home)s
INSTALL_FAILED=()
bold() { :; }
success() { echo "success:$*"; }
error() { :; }
%(helpers)s
step() {
%(block)s
}
step
echo reached
for failed in ${INSTALL_FAILED[@]+"${INSTALL_FAILED[@]}"}; do echo "recorded:$failed"; done
"""


def wiring(failures, outputs, root):
    text = open(INSTALLER, encoding="utf-8").read()
    block = re.search(r'^  local staged_secrets=.*?^  fi$', text, re.DOTALL | re.MULTILINE)
    helpers = [re.search(r"^%s\(\) \{$.*?^\}$" % name, text, re.DOTALL | re.MULTILINE)
               for name in ("shell_command", "fail_step")]
    check(failures, "install.sh carries the staged secrets step, shell_command and fail_step",
          bool(block) and all(helpers))
    if not block or not all(helpers):
        return
    bash = shutil.which("bash")
    empty = os.path.join(root, "no-python")
    os.makedirs(empty)

    def drive(home, path=None):
        script = os.path.join(root, "drive.sh")
        with open(script, "w") as handle:
            handle.write(DRIVER % {"repo": shlex.quote(REPO), "home": shlex.quote(home.home),
                                   "helpers": "\n".join(h.group(0) for h in helpers), "block": block.group(0)})
        environment = dict(os.environ)
        if path:
            environment["PATH"] = path
        done = subprocess.run([bash, script], env=environment, capture_output=True, text=True, timeout=60)
        outputs.append(done.stdout + done.stderr)
        return done

    home = Home(root, "wired-merge")
    home.plant(home.staged, 'export A="planted-a-new"\n')
    home.plant(home.target, "export HAND=planted-hand\nexport A=planted-a-old\n", mode=0o644)
    done = drive(home)
    check(failures, "the installer step merges: a hand-written line survives and the staged name is replaced",
          done.returncode == 0 and "reached" in done.stdout and "recorded:" not in done.stdout
          and home.read() == b'export HAND=planted-hand\nexport A="planted-a-new"\n' and home.mode() == 0o600,
          done.stdout + done.stderr)

    home = Home(root, "wired-refused")
    home.plant(home.staged, 'export A="planted-bad$x"\n')
    home.plant(home.target, "export HAND=planted-hand\n")
    done = drive(home)
    retry = re.search(r"recorded:.*Retry with: (.*)$", done.stdout, re.MULTILINE)
    check(failures, "a refusal goes to fail_step with a retry command and does not abort the installer",
          done.returncode == 0 and "reached" in done.stdout and bool(retry)
          and home.read() == b"export HAND=planted-hand\n", done.stdout + done.stderr)
    if retry:
        replay = subprocess.run([bash, "-c", retry.group(1)], capture_output=True, text=True, timeout=60)
        outputs.append(replay.stdout + replay.stderr)
        check(failures, "the retry command runs as printed and refuses the same line",
              replay.returncode == 1 and "line 1" in replay.stdout, replay.stdout + replay.stderr)

    home = Home(root, "wired-no-python")
    home.plant(home.staged, 'export A="planted-a-new"\n')
    home.plant(home.target, "export HAND=planted-hand\n")
    done = drive(home, path=empty)
    check(failures, "a missing python3 goes to fail_step and does not abort the installer",
          done.returncode == 0 and "reached" in done.stdout and "recorded:" in done.stdout
          and "python3" in done.stdout and home.read() == b"export HAND=planted-hand\n",
          done.stdout + done.stderr)

    home = Home(root, "wired-absent")
    done = drive(home)
    check(failures, "no staged file makes the step a silent no-op",
          done.returncode == 0 and done.stdout == "reached\n" and home.read() is None, done.stdout + done.stderr)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        return 0
    failures = []
    outputs = []
    with tempfile.TemporaryDirectory() as root:
        cases(failures, outputs, root)
        agreement(failures, outputs, root)
        wiring(failures, outputs, root)
    leaked = sorted({value for value in PLANTED for output in outputs if value in output})
    check(failures, "no planted value appears in stdout or stderr on any path", not leaked, ", ".join(leaked))
    if failures:
        print("FAILED: %d check(s)" % len(failures))
        return 1
    print("ok: merge-staged-secrets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
