#!/usr/bin/env python3
import argparse
import os
import re
import shutil
import subprocess
import sys

HOST = "github.com"
GIT_HOSTS = (HOST, "gist." + HOST)
HELPER = '!cd && PATH="$PATH:$HOME/.local/share/mise/shims" gh auth git-credential'
NAME = "GITHUB_PERSONAL_ACCESS_TOKEN"
TIMEOUT = 60
ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*?)\s*$")
SHELL_SYNTAX = re.compile(r"[$`\\]")


class Failed(Exception):
    pass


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


def find_gh(home):
    shims = os.path.join(home, ".local", "share", "mise", "shims")
    return shutil.which("gh", path=os.pathsep.join([os.environ.get("PATH", ""), shims]))


def run(binary, *args, stdin=None):
    environment = {key: value for key, value in os.environ.items() if key not in ("GH_TOKEN", "GITHUB_TOKEN")}
    feed = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    try:
        return subprocess.run([binary, *args], env=environment, capture_output=True, text=True,
                              timeout=TIMEOUT, **feed)
    except subprocess.TimeoutExpired:
        raise Failed("%s %s timed out after %ds" % (os.path.basename(binary), " ".join(args), TIMEOUT))
    except OSError as error:
        raise Failed("%s %s could not run: %s" % (os.path.basename(binary), " ".join(args), error.strerror))


def require(done, token=None):
    if done.returncode != 0:
        said = " ".join((done.stderr + " " + done.stdout).split())
        if token:
            said = said.replace(token, "<token>")
        raise Failed("%s %s exited %d: %s" % (os.path.basename(done.args[0]), " ".join(done.args[1:]),
                                              done.returncode, said or "no output"))


def point_git_at_gh(binary):
    if run(binary, "auth", "token", "--hostname", HOST).returncode != 0:
        return "skipped: gh is not logged in to %s" % HOST
    for host in GIT_HOSTS:
        key = "credential.https://%s.helper" % host
        require(run("git", "config", "--global", "--replace-all", key, ""))
        require(run("git", "config", "--global", "--add", key, HELPER))
    return "git uses gh for %s" % " and ".join(GIT_HOSTS)


def log_in(binary, home):
    secrets = os.path.join(home, ".secrets")
    token, refused = from_secrets(NAME, secrets)
    if refused:
        raise Failed('%s sets %s in a form this reader does not evaluate. Write it as: export %s="<value>"'
                     % (secrets, NAME, NAME))
    if not token:
        return "skipped: %s is not set in %s" % (NAME, secrets)
    stored = run(binary, "auth", "token", "--hostname", HOST)
    if stored.returncode == 0 and stored.stdout.strip() == token:
        return "already logged in to %s with %s" % (HOST, NAME)
    require(run(binary, "auth", "login", "--hostname", HOST, "--with-token", stdin=token + "\n"), token)
    replaced = stored.returncode == 0 and stored.stdout.strip()
    return "%s %s with %s" % ("replaced the stored token for" if replaced else "logged in to", HOST, NAME)


def seed(home, for_git):
    binary = find_gh(home)
    if not binary:
        return "skipped: gh is not on PATH or in %s" % os.path.join(home, ".local", "share", "mise", "shims")
    return point_git_at_gh(binary) if for_git else log_in(binary, home)


def main(argv):
    parser = argparse.ArgumentParser(prog="seed-gh-auth.py")
    parser.add_argument("--git", action="store_true")
    parser.add_argument("home")
    args = parser.parse_args(argv[1:])
    try:
        print(seed(args.home, args.git))
    except Failed as error:
        print("failed: %s" % error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
