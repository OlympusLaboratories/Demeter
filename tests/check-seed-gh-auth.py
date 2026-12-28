#!/usr/bin/env python3
import importlib.machinery
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SCRIPT = os.path.join(REPO, "lib", "seed-gh-auth.py")
INSTALLER = os.path.join(REPO, "install.sh")
READER = "forge-token.py"
NAME = "GITHUB_PERSONAL_ACCESS_TOKEN"
TOKEN = "planted-token-new"
OLD = "planted-token-old"
UNSET = ("GITHUB_PERSONAL_ACCESS_TOKEN", "GITLAB_PERSONAL_ACCESS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN",
         "GH_CONFIG_DIR", "GH_HOST", "XDG_CONFIG_HOME", "GIT_CONFIG_GLOBAL")
HELPER = '!cd && PATH="$PATH:$HOME/.local/share/mise/shims" gh auth git-credential'
STALE = "!/opt/homebrew/bin/gh auth git-credential"

RULES = """lib/seed-gh-auth.py logs gh in to github.com with the
GITHUB_PERSONAL_ACCESS_TOKEN that ~/.secrets sets, and with --git makes gh git's
credential helper, so git push works on a fresh rdev instance with no manual
step. Every case runs against a planted HOME and a stub gh on a planted PATH,
never the real gh, its config, the real ~/.secrets or the real ~/.gitconfig:

  no gh                     on PATH or in <home>/.local/share/mise/shims exits 0
                            with skipped:, and a gh found only in those shims
                            is used
  no token                  (no ~/.secrets, or an empty value) exits 0 with
                            skipped: and runs no gh command
  a value the reader        ($, a backtick, a backslash) exits 1 naming the file
  would refuse              and the variable, runs no gh command, never runs it
  no stored login           runs gh auth login --with-token with the token on
                            stdin; the token is in no argv
  the same stored token     runs no login, so a second run is a fixed point
  a different stored token  (a rotated one) is replaced by a login
  GH_TOKEN or GITHUB_TOKEN  in the environment never reaches gh, so the
                            stored login is the one compared and written
  a failed login            exits 1 naming the gh command, with the token
                            scrubbed from the gh output it relays
  no planted token          appears in stdout or stderr on any path

With --git it reads no ~/.secrets and runs no login:

  no gh, or no stored       exits 0 with skipped: and leaves ~/.gitconfig alone
  login
  a stored login            sets the helper for github.com and gist.github.com to
                            an empty line, then one that finds gh when git runs
                            it. a stale absolute path is replaced, every other
                            setting stays, and a second run changes no byte
  the helper itself         answers git credential fill with a gh that is only in
                            the mise shims, and runs it from HOME: a shim refuses
                            to run in a directory whose mise config is untrusted
  a locked ~/.gitconfig     exits 1 naming git config

The token parse is a copy of forge-token.py's, so every discovered profile's
forge-token.py must read the same value, or refuse, for every planted line.

And the installer wires it: the block after the fable-consent step, lifted out
of install.sh and run under set -e with stubbed output and install.sh's own
SKIP_LIST, logs gh in on linux, the rdev box, does nothing on mac or pi, and
sends a failure to fail_step with a retry command that runs as printed, without
aborting. SKIP_LIST must carry "gh-auth:mac" and "gh-auth:pi" and no entry that
skips linux; a gh-auth entry for the machine, or for both, silences the step.
The git-credential block after it sets the helper on mac and linux, and SKIP_LIST
must carry "git-credential:pi" alone, which silences it there."""

STUB = """#!%(python)s
import json
import os
import sys

state = os.environ["GH_CONFIG_DIR"]
stored = os.path.join(state, "token")
data = sys.stdin.read()
seen = sorted(name for name in ("GH_TOKEN", "GITHUB_TOKEN") if name in os.environ)
with open(os.path.join(state, "calls.jsonl"), "a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "stdin": data, "env": seen}) + "\\n")
verb = sys.argv[1:3]


def answer(code, text):
    (sys.stdout if code == 0 else sys.stderr).write(text + "\\n")
    sys.exit(code)


if verb == ["auth", "token"]:
    if os.environ.get("GH_TOKEN"):
        answer(0, os.environ["GH_TOKEN"])
    if not os.path.exists(stored):
        answer(1, "no oauth token found for github.com")
    answer(0, open(stored).read())
if verb == ["auth", "login"]:
    if seen:
        answer(1, "The value of the GH_TOKEN environment variable is being used for authentication.")
    if os.path.exists(os.path.join(state, "fail-login")):
        answer(1, "error validating token " + data)
    with open(stored, "w") as handle:
        handle.write(data.strip())
    answer(0, "")
if verb == ["auth", "git-credential"]:
    answer(0, "username=planted-user\\npassword=" + os.path.realpath(os.getcwd()))
answer(1, "unexpected gh call")
"""

DRIVER = """set -euo pipefail
REPO_DIR=%(repo)s
home=%(home)s
machine=%(machine)s
SKIP_LIST=(%(skip)s)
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


def check(failures, label, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", label, (" -- " + detail) if detail and not ok else ""))
    if not ok:
        failures.append(label)


class Home:
    def __init__(self, root, name):
        self.root = os.path.join(root, name)
        self.home = os.path.join(self.root, "home")
        self.config = os.path.join(self.home, ".config", "gh")
        self.bin = os.path.join(self.root, "bin")
        self.shims = os.path.join(self.home, ".local", "share", "mise", "shims")
        self.gitconfig = os.path.join(self.home, ".gitconfig")
        os.makedirs(self.config)
        os.makedirs(self.bin)
        os.symlink(shutil.which("git"), os.path.join(self.bin, "git"))

    def write(self, path, text, mode=0o600):
        with open(path, "w") as handle:
            handle.write(text)
        os.chmod(path, mode)

    def secrets(self, value):
        self.write(os.path.join(self.home, ".secrets"), "export OTHER=planted-other\nexport %s=%s\n" % (NAME, value))

    def stub(self, where=None):
        where = where or self.bin
        os.makedirs(where, exist_ok=True)
        self.write(os.path.join(where, "gh"), STUB % {"python": sys.executable}, mode=0o755)

    def store(self, token):
        self.write(os.path.join(self.config, "token"), token)

    def mark(self, name):
        self.write(os.path.join(self.config, name), "")

    def stored(self):
        path = os.path.join(self.config, "token")
        return open(path).read() if os.path.exists(path) else None

    def calls(self):
        path = os.path.join(self.config, "calls.jsonl")
        return [json.loads(line) for line in open(path)] if os.path.exists(path) else []

    def helpers(self, host):
        done = subprocess.run(["git", "config", "--global", "--get-all", "credential.https://%s.helper" % host],
                              env=self.env(), capture_output=True, text=True, timeout=120)
        return done.stdout.splitlines()

    def env(self, extra=None):
        environment = {key: value for key, value in os.environ.items() if key not in UNSET}
        environment.update(HOME=self.home, XDG_CONFIG_HOME=os.path.join(self.home, ".config"),
                           GH_CONFIG_DIR=self.config, PATH=self.bin)
        environment.update(extra or {})
        return environment


def verbs(calls):
    return [" ".join(call["argv"][:2]) for call in calls]


def run(outputs, home, extra=None, flags=()):
    done = subprocess.run([sys.executable, SCRIPT, *flags, home.home], env=home.env(extra), capture_output=True,
                          text=True, stdin=subprocess.DEVNULL, timeout=120)
    outputs.append(done.stdout + done.stderr)
    return done.returncode, done.stdout


def cases(failures, outputs, root):
    count = iter(range(1000))

    def fresh(stub=True):
        home = Home(root, "home-%d" % next(count))
        if stub:
            home.stub()
        return home

    home = fresh(stub=False)
    home.secrets('"%s"' % TOKEN)
    code, out = run(outputs, home)
    check(failures, "no gh on PATH or in the planted mise shims exits 0 with skipped:",
          code == 0 and out.startswith("skipped: gh") and home.shims in out, out)

    home = fresh(stub=False)
    home.stub(home.shims)
    home.secrets('"%s"' % TOKEN)
    code, out = run(outputs, home)
    check(failures, "a gh found only in <home>/.local/share/mise/shims is used",
          code == 0 and verbs(home.calls()) == ["auth token", "auth login"]
          and home.stored() == TOKEN, out)

    home = fresh()
    code, out = run(outputs, home)
    check(failures, "no ~/.secrets exits 0 with skipped: and runs no gh command",
          code == 0 and out.startswith("skipped: %s is not set" % NAME) and home.calls() == [], out)

    home = fresh()
    home.secrets('""')
    code, out = run(outputs, home)
    check(failures, "an empty value exits 0 with skipped: and runs no gh command",
          code == 0 and out.startswith("skipped: %s is not set" % NAME) and home.calls() == [], out)

    marker = os.path.join(root, "ran")
    for label, value in (("$(...)", '"%s$(touch %s)"' % (TOKEN, marker)), ("a backtick", "`touch %s`" % marker),
                         ("a backslash", '"%s\\x"' % TOKEN)):
        home = fresh()
        home.secrets(value)
        code, out = run(outputs, home)
        check(failures, "a value with %s exits 1 naming the file and the variable, and runs no gh command" % label,
              code == 1 and out.startswith("failed:") and NAME in out and ".secrets" in out
              and home.calls() == [], out)
    check(failures, "a refused value is never run", not os.path.exists(marker))

    home = fresh()
    home.secrets('"%s"' % TOKEN)
    code, out = run(outputs, home)
    calls = home.calls()
    check(failures, "no stored login: gh auth token, then login, both for github.com",
          code == 0 and verbs(calls) == ["auth token", "auth login"]
          and all(call["argv"][2:4] == ["--hostname", "github.com"] for call in calls)
          and "logged in to github.com" in out, out)
    login = [call for call in calls if call["argv"][:2] == ["auth", "login"]]
    check(failures, "the login reads the token on stdin with --with-token, and gh stores it",
          bool(login) and login[0]["stdin"] == TOKEN + "\n" and "--with-token" in login[0]["argv"]
          and home.stored() == TOKEN)
    check(failures, "the token is in no gh argv", not any(TOKEN in arg for call in calls for arg in call["argv"]))
    check(failures, "only the login is given stdin", all(call["stdin"] == "" for call in calls if call not in login))
    code, out = run(outputs, home)
    check(failures, "a second run runs no login",
          code == 0 and verbs(home.calls()[len(calls):]) == ["auth token"]
          and out.startswith("already logged in to github.com"), out)

    home = fresh()
    home.secrets("'%s'" % TOKEN)
    home.store(TOKEN)
    code, out = run(outputs, home)
    check(failures, "the same stored token runs no login",
          code == 0 and verbs(home.calls()) == ["auth token"], out)

    home = fresh()
    home.secrets(TOKEN)
    home.store(OLD)
    code, out = run(outputs, home)
    check(failures, "a different stored token is replaced by a login, and the output says so",
          code == 0 and verbs(home.calls()) == ["auth token", "auth login"]
          and home.stored() == TOKEN and out.startswith("replaced the stored token for github.com"), out)

    home = fresh()
    home.secrets('"%s"' % TOKEN)
    code, out = run(outputs, home, {"GH_TOKEN": OLD, "GITHUB_TOKEN": OLD})
    check(failures, "GH_TOKEN and GITHUB_TOKEN never reach gh, so the stored login is compared and written",
          code == 0 and all(call["env"] == [] for call in home.calls()) and home.stored() == TOKEN, out)

    home = fresh()
    home.secrets('"%s"' % TOKEN)
    home.mark("fail-login")
    code, out = run(outputs, home)
    check(failures, "a failed login exits 1 naming gh auth login and scrubs the token gh echoed",
          code == 1 and out.startswith("failed: gh auth login") and "<token>" in out and TOKEN not in out
          and verbs(home.calls()) == ["auth token", "auth login"], out)

    check(failures, "a login writes no git config", not os.path.exists(home.gitconfig))


def git_cases(failures, outputs, root):
    git = ("--git",)

    home = Home(root, "git-no-gh")
    code, out = run(outputs, home, flags=git)
    check(failures, "--git with no gh exits 0 with skipped: and writes no git config",
          code == 0 and out.startswith("skipped: gh is not on PATH") and not os.path.exists(home.gitconfig), out)

    home = Home(root, "git-no-login")
    home.stub()
    home.secrets('"%s"' % TOKEN)
    code, out = run(outputs, home, {"GH_TOKEN": OLD}, git)
    check(failures, "--git with no stored login exits 0 with skipped:, logs nothing in and writes no git config",
          code == 0 and out.startswith("skipped: gh is not logged in") and verbs(home.calls()) == ["auth token"]
          and not os.path.exists(home.gitconfig), out)

    home = Home(root, "git-login")
    home.stub(home.shims)
    home.store(TOKEN)
    home.write(home.gitconfig, '[user]\n\tname = planted\n[credential "https://github.com"]\n\thelper =\n'
                               '\thelper = %s\n' % STALE)
    code, out = run(outputs, home, flags=git)
    hosts = ("github.com", "gist.github.com")
    check(failures, "--git replaces a stale helper and sets the same one for github.com and gist.github.com",
          code == 0 and out.startswith("git uses gh") and all(home.helpers(host) == ["", HELPER] for host in hosts),
          out + repr([home.helpers(host) for host in hosts]))
    written = open(home.gitconfig).read()
    check(failures, "--git keeps the other settings and runs no login",
          "name = planted" in written and verbs(home.calls()) == ["auth token"], written)
    code, out = run(outputs, home, flags=git)
    check(failures, "a second --git run changes no byte", code == 0 and open(home.gitconfig).read() == written, out)

    elsewhere = os.path.join(home.root, "elsewhere")
    os.makedirs(elsewhere)
    filled = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                            env=home.env({"GIT_TERMINAL_PROMPT": "0"}), cwd=elsewhere, capture_output=True,
                            text=True, timeout=120)
    check(failures, "git gets its credential from a gh only in the mise shims, run from HOME",
          filled.returncode == 0 and "username=planted-user" in filled.stdout
          and "password=%s\n" % os.path.realpath(home.home) in filled.stdout, filled.stdout + filled.stderr)

    home.write(home.gitconfig + ".lock", "")
    code, out = run(outputs, home, flags=git)
    check(failures, "--git against a locked ~/.gitconfig exits 1 naming git config",
          code == 1 and out.startswith("failed: git config --global") and "lock" in out, out)


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def agreement(failures, root):
    profiles = discover("scripts")
    if not profiles:
        check(failures, vacuous("scripts"), False)
    seed = load("seed_gh_auth", SCRIPT)
    lines = ['export NAME="planted-a"', "NAME='planted-$b'", "export NAME=planted-c", 'export NAME="planted-$(d)"',
             "export NAME=`planted-e`", 'export NAME="planted\\f"', 'export NAME="planted-g', 'export NAME=""',
             "export NAME=planted h", "export NAME=planted-i\nexport NAME=planted-j", "",
             '  export   NAME="planted-k"   ', "NAME='planted-l\nstill'"]
    paths = []
    for number, line in enumerate(lines):
        path = os.path.join(root, "agreement-%d" % number)
        with open(path, "w") as handle:
            handle.write(line.replace("NAME", NAME) + "\n")
        paths.append(path)
    for profile in profiles:
        reader = load("forge_token_%s" % re.sub(r"\W", "_", profile),
                      os.path.join(REPO, "profiles", profile, ".claude", "scripts", READER))
        differs = [lines[index] for index, path in enumerate(paths)
                   if seed.from_secrets(NAME, path) != reader.from_secrets(NAME, path)]
        check(failures, "%s's %s reads or refuses every planted line as the seed does" % (profile, READER),
              not differs, "; ".join(repr(line) for line in differs))


def wiring(failures, outputs, root):
    text = open(INSTALLER, encoding="utf-8").read()
    block = re.search(r'^  if ! should_skip "gh-auth" "\$machine".*?^  fi$', text, re.DOTALL | re.MULTILINE)
    helpers = [re.search(r"^%s\(\) \{$.*?^\}$" % name, text, re.DOTALL | re.MULTILINE)
               for name in ("shell_command", "fail_step", "should_skip")]
    check(failures, "install.sh carries the gh-auth step, shell_command, fail_step and should_skip",
          bool(block) and all(helpers))
    if not block or not all(helpers):
        return
    check(failures, "the gh-auth step follows the fable-consent step and precedes the vendor skills",
          text.find('should_skip "fable-consent"') < block.start() < text.find("local vendor_manifest="))
    check(failures, "the step passes the home directory to lib/seed-gh-auth.py",
          'python3 "$REPO_DIR/lib/seed-gh-auth.py" "$home"' in block.group(0))
    skip_list = re.search(r"^SKIP_LIST=\((.*?)^\)", text, re.DOTALL | re.MULTILINE)
    check(failures, "install.sh declares SKIP_LIST", bool(skip_list))
    if not skip_list:
        return
    git_block = re.search(r'^  if ! should_skip "git-credential" "\$machine".*?^  fi$', text, re.DOTALL | re.MULTILINE)
    check(failures, "the git-credential step follows the gh-auth step and passes --git and the home directory",
          bool(git_block) and git_block.start() > block.end()
          and 'python3 "$REPO_DIR/lib/seed-gh-auth.py" --git "$home"' in git_block.group(0))
    if not git_block:
        return
    check(failures, "SKIP_LIST carries git-credential:pi and no other git-credential entry",
          re.findall(r'^\s*"(git-credential:[^"]*)"', skip_list.group(1), re.MULTILINE) == ["git-credential:pi"])
    defaults = re.findall(r'^\s*"(gh-auth:[^"]*)"', skip_list.group(1), re.MULTILINE)
    check(failures, "SKIP_LIST carries gh-auth:mac and gh-auth:pi, and no gh-auth entry that skips linux",
          sorted(defaults) == ["gh-auth:mac", "gh-auth:pi"], ", ".join(defaults))
    bash = shutil.which("bash")

    def drive(home, skip=skip_list.group(1), machine="linux", step=block):
        script = os.path.join(home.root, "drive.sh")
        with open(script, "w") as handle:
            handle.write(DRIVER % {"repo": shlex.quote(REPO), "home": shlex.quote(home.home), "skip": skip,
                                   "machine": machine, "helpers": "\n".join(h.group(0) for h in helpers),
                                   "block": step.group(0)})
        done = subprocess.run([bash, script], env=home.env(), capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=120)
        outputs.append(done.stdout + done.stderr)
        return done

    def wired(name):
        home = Home(root, name)
        home.stub()
        os.symlink(sys.executable, os.path.join(home.bin, "python3"))
        home.secrets('"%s"' % TOKEN)
        return home

    home = wired("wired-login")
    done = drive(home)
    check(failures, "under install.sh's SKIP_LIST, the step logs gh in on linux and reports it",
          done.returncode == 0 and "success:  gh: logged in to github.com" in done.stdout
          and "recorded:" not in done.stdout and done.stdout.endswith("reached\n") and home.stored() == TOKEN,
          done.stdout + done.stderr)

    for machine in ("mac", "pi"):
        home = wired("wired-default-%s" % machine)
        done = drive(home, machine=machine)
        check(failures, "under install.sh's SKIP_LIST, the step is a silent no-op on %s" % machine,
              done.returncode == 0 and done.stdout == "reached\n" and home.calls() == [], done.stdout + done.stderr)

    for entry in ("gh-auth:linux", "gh-auth:both"):
        home = wired("wired-skip-%s" % entry.split(":")[1])
        done = drive(home, skip='"%s"' % entry)
        check(failures, "SKIP_LIST %s makes the step a silent no-op on linux" % entry,
              done.returncode == 0 and done.stdout == "reached\n" and home.calls() == [], done.stdout + done.stderr)

    home = wired("wired-failed")
    home.mark("fail-login")
    done = drive(home)
    retry = re.search(r"^recorded:.*Retry with: (.*)$", done.stdout, re.MULTILINE)
    check(failures, "a failed login goes to fail_step with a retry command and does not abort the installer",
          done.returncode == 0 and "reached" in done.stdout and bool(retry), done.stdout + done.stderr)
    if retry:
        replay = subprocess.run([bash, "-c", retry.group(1)], env=home.env(), capture_output=True, text=True,
                                stdin=subprocess.DEVNULL, timeout=120)
        outputs.append(replay.stdout + replay.stderr)
        check(failures, "the retry command runs as printed and fails the same way",
              replay.returncode == 1 and replay.stdout.startswith("failed: gh auth login"),
              replay.stdout + replay.stderr)

    for machine, reported, helpers_set in (("mac", "success:  git: git uses gh", ["", HELPER]),
                                           ("linux", "success:  git: git uses gh", ["", HELPER]), ("pi", "", [])):
        home = wired("wired-git-%s" % machine)
        home.store(OLD)
        done = drive(home, machine=machine, step=git_block)
        check(failures, "under install.sh's SKIP_LIST, the git-credential step on %s %s, and never logs in"
              % (machine, "sets the helper" if helpers_set else "is a silent no-op"),
              done.returncode == 0 and done.stdout.startswith(reported or "reached") and "recorded:" not in done.stdout
              and home.helpers("github.com") == helpers_set and home.stored() == OLD, done.stdout + done.stderr)

    home = wired("wired-git-failed")
    home.store(OLD)
    home.write(home.gitconfig + ".lock", "")
    done = drive(home, step=git_block)
    retry = re.search(r"^recorded:.*Retry with: (.*)$", done.stdout, re.MULTILINE)
    check(failures, "a locked ~/.gitconfig goes to fail_step and does not abort the installer",
          done.returncode == 0 and "reached" in done.stdout and bool(retry) and "--git" in retry.group(1),
          done.stdout + done.stderr)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        return 0
    failures = []
    outputs = []
    with tempfile.TemporaryDirectory() as root:
        cases(failures, outputs, root)
        git_cases(failures, outputs, root)
        agreement(failures, root)
        wiring(failures, outputs, root)
    leaked = sorted({value for value in (TOKEN, OLD) for output in outputs if value in output})
    check(failures, "no planted token appears in stdout or stderr on any path", not leaked, ", ".join(leaked))
    if failures:
        print("FAILED: %d check(s)" % len(failures))
        return 1
    print("ok: seed-gh-auth")
    return 0


if __name__ == "__main__":
    sys.exit(main())
