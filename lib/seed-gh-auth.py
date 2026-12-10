#!/usr/bin/env python3
import os
import re
import shutil
import subprocess
import sys

HOST = "github.com"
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


def gh(binary, *args, stdin=None):
    environment = {key: value for key, value in os.environ.items() if key not in ("GH_TOKEN", "GITHUB_TOKEN")}
    feed = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    try:
        return subprocess.run([binary, *args], env=environment, capture_output=True, text=True,
                              timeout=TIMEOUT, **feed)
    except subprocess.TimeoutExpired:
        raise Failed("gh %s timed out after %ds" % (" ".join(args), TIMEOUT))
    except OSError as error:
        raise Failed("gh %s could not run: %s" % (" ".join(args), error.strerror))


def require(done, token):
    if done.returncode != 0:
        said = " ".join((done.stderr + " " + done.stdout).replace(token, "<token>").split())
        raise Failed("gh %s exited %d: %s" % (" ".join(done.args[1:]), done.returncode, said or "no output"))


def seed(home):
    binary = find_gh(home)
    if not binary:
        return "skipped: gh is not on PATH or in %s" % os.path.join(home, ".local", "share", "mise", "shims")
    secrets = os.path.join(home, ".secrets")
    token, refused = from_secrets(NAME, secrets)
    if refused:
        raise Failed('%s sets %s in a form this reader does not evaluate. Write it as: export %s="<value>"'
                     % (secrets, NAME, NAME))
    if not token:
        return "skipped: %s is not set in %s" % (NAME, secrets)
    stored = gh(binary, "auth", "token", "--hostname", HOST)
    if stored.returncode == 0 and stored.stdout.strip() == token:
        outcome = "already logged in to %s with %s" % (HOST, NAME)
    else:
        require(gh(binary, "auth", "login", "--hostname", HOST, "--with-token", stdin=token + "\n"), token)
        replaced = stored.returncode == 0 and stored.stdout.strip()
        outcome = "%s %s with %s" % ("replaced the stored token for" if replaced else "logged in to", HOST, NAME)
    require(gh(binary, "auth", "setup-git", "--hostname", HOST), token)
    return "%s; git uses gh for %s" % (outcome, HOST)


def main(argv):
    if len(argv) != 2:
        print("usage: seed-gh-auth.py <home>", file=sys.stderr)
        return 2
    try:
        print(seed(argv[1]))
    except Failed as error:
        print("failed: %s" % error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
