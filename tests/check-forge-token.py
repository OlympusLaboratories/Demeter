#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

READER = 'forge-token.py'
GITHUB_ADAPTER = 'github-api.sh'
GITLAB_ADAPTER = 'gitlab-api.sh'
HUB = 'GITHUB_PERSONAL_ACCESS_TOKEN'
LAB = 'GITLAB_PERSONAL_ACCESS_TOKEN'
UNSET = (HUB, LAB, 'GH_TOKEN', 'GITHUB_TOKEN')

RULES = """both forge tokens are read from one line in ~/.secrets, by one reader

scripts/forge-token.py prints one variable's value from ~/.secrets, and both
forge helpers call it: github-api.sh for GITHUB_PERSONAL_ACCESS_TOKEN, and
gitlab-api.sh for GITLAB_PERSONAL_ACCESS_TOKEN with --mcp-server gitlab, which
lets it fall back to ~/.claude/.mcp.json on an rdev box. For every profile that
ships its own .claude/scripts, this asserts, from a planted HOME with every
token variable removed from the environment:

  the reader accepts export NAME="v", NAME='v' and NAME=v
  the last line for a name wins
  an empty value is not set
  a value it would have to evaluate is refused, never run: $(touch m), `touch m`
      and a bare $(touch m) leave m absent, print nothing on stdout and exit 1
  a trailing comment is refused rather than read into the token
  no ~/.secrets exits 1 and names both the file and the variable
  .mcp.json is read only when --mcp-server names the server
  ~/.secrets wins over .mcp.json, and a refused line falls back to .mcp.json
      when --mcp-server names the server
  github-api.sh's load_token() returns the ~/.secrets value through a symlink,
      as ~/.claude/scripts links it, and exits when only .mcp.json holds one
  gitlab-api.sh sends the ~/.secrets value, then the .mcp.json value, and calls
      no curl at all when neither has one

No value is ever printed: each case reports ok or fail by label. Nothing reaches
the network: github-api.sh is driven through load_token() alone, and gitlab-api.sh
runs against a stub curl that only records the header it was handed.
"""

STUB_CURL = """#!/bin/sh
for arg in "$@"; do
  case "$arg" in
    PRIVATE-TOKEN:*) printf '%s\\n' "$arg" >> "$FORGE_TOKEN_CURL_LOG" ;;
  esac
done
printf '%s\\n' '{"username": "u", "id": 1, "name": "n"}'
"""

LOAD_TOKEN = """
import importlib.machinery, importlib.util, sys
loader = importlib.machinery.SourceFileLoader('adapter_forge_token', sys.argv[1])
spec = importlib.util.spec_from_loader('adapter_forge_token', loader)
module = importlib.util.module_from_spec(spec)
loader.exec_module(module)
print('match' if module.load_token() == sys.argv[2] else 'mismatch')
"""


class Home:
    def __init__(self):
        self.scratch = tempfile.mkdtemp()
        self.home = os.path.join(self.scratch, 'home')
        self.bin = os.path.join(self.scratch, 'bin')
        os.makedirs(os.path.join(self.home, '.claude'))
        os.makedirs(self.bin)
        self.log = os.path.join(self.scratch, 'curl.log')
        stub = os.path.join(self.bin, 'curl')
        with open(stub, 'w') as handle:
            handle.write(STUB_CURL)
        os.chmod(stub, 0o755)

    def secrets(self, text):
        with open(os.path.join(self.home, '.secrets'), 'w') as handle:
            handle.write(text)

    def mcp(self, servers):
        with open(os.path.join(self.home, '.claude', '.mcp.json'), 'w') as handle:
            json.dump({'mcpServers': {
                server: {'env': {name: value}} for server, (name, value) in servers.items()
            }}, handle)

    def env(self):
        environment = {key: value for key, value in os.environ.items() if key not in UNSET}
        environment['HOME'] = self.home
        environment['PATH'] = self.bin + os.pathsep + environment.get('PATH', '')
        environment['FORGE_TOKEN_CURL_LOG'] = self.log
        return environment

    def run(self, argv):
        return subprocess.run(argv, env=self.env(), capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)

    def sent(self):
        if not os.path.exists(self.log):
            return None
        with open(self.log) as handle:
            return handle.read().split('\n')

    def link(self, target):
        linked = os.path.join(self.scratch, 'links')
        os.makedirs(linked, exist_ok=True)
        path = os.path.join(linked, os.path.basename(target))
        os.symlink(target, path)
        return path

    def close(self):
        subprocess.run(['rm', '-rf', self.scratch], check=False)


class Report:
    def __init__(self, label):
        self.label = label
        self.passed = 0
        self.failed = 0

    def expect(self, what, ok):
        if ok:
            print('  ok   — %s: %s' % (self.label, what))
            self.passed += 1
        else:
            print('  fail — %s: %s' % (self.label, what))
            self.failed += 1


def reader_cases(report, reader):
    accepted = (
        ('export NAME="v" is read', 'export %s="planted-double"\n' % HUB, 'planted-double'),
        ("NAME='v' is read", "%s='planted-single'\n" % HUB, 'planted-single'),
        ('NAME=v is read', '%s=planted-bare\n' % HUB, 'planted-bare'),
        ('the last line for a name wins',
         'export %s="planted-first"\nexport %s="planted-last"\n' % (HUB, HUB), 'planted-last'),
    )
    for what, text, want in accepted:
        home = Home()
        home.secrets(text)
        done = home.run([reader, HUB])
        report.expect(what, done.returncode == 0 and done.stdout == want)
        home.close()

    home = Home()
    home.secrets('export %s=""\n' % HUB)
    done = home.run([reader, HUB])
    report.expect('an empty value is not set', done.returncode == 1 and done.stdout == ''
                  and 'is not set' in done.stderr)
    home.close()

    for what, form in (('$(...) in double quotes', '"$(touch %s)"'),
                       ('a backtick in double quotes', '"`touch %s`"'),
                       ('a bare $(...)', '$(touch %s)')):
        home = Home()
        marker = os.path.join(home.scratch, 'ran')
        home.secrets('export %s=%s\n' % (HUB, form % marker))
        done = home.run([reader, HUB])
        report.expect('%s is refused and never run' % what,
                      done.returncode == 1 and done.stdout == '' and not os.path.exists(marker)
                      and 'does not evaluate' in done.stderr)
        home.close()

    home = Home()
    home.secrets('export %s="planted-commented" # note\n' % HUB)
    done = home.run([reader, HUB])
    report.expect('a trailing comment is refused', done.returncode == 1 and done.stdout == ''
                  and 'planted-commented' not in done.stderr)
    home.close()

    home = Home()
    done = home.run([reader, HUB])
    report.expect('no ~/.secrets exits 1 naming the file and the variable',
                  done.returncode == 1 and done.stdout == ''
                  and os.path.join(home.home, '.secrets') in done.stderr and HUB in done.stderr)
    home.close()

    home = Home()
    home.mcp({'gitlab': (LAB, 'planted-mcp')})
    plain = home.run([reader, LAB])
    asked = home.run([reader, LAB, '--mcp-server', 'gitlab'])
    report.expect('.mcp.json is read only when --mcp-server names the server',
                  plain.returncode == 1 and plain.stdout == ''
                  and asked.returncode == 0 and asked.stdout == 'planted-mcp')
    home.close()

    home = Home()
    home.secrets('export %s="planted-secrets"\n' % LAB)
    home.mcp({'gitlab': (LAB, 'planted-mcp')})
    done = home.run([reader, LAB, '--mcp-server', 'gitlab'])
    report.expect('~/.secrets wins over .mcp.json', done.returncode == 0 and done.stdout == 'planted-secrets')
    home.close()

    home = Home()
    home.secrets('export %s="$(true)"\n' % LAB)
    home.mcp({'gitlab': (LAB, 'planted-mcp')})
    done = home.run([reader, LAB, '--mcp-server', 'gitlab'])
    report.expect('a refused line falls back to .mcp.json when the server is named',
                  done.returncode == 0 and done.stdout == 'planted-mcp')
    home.close()

    home = Home()
    done = home.run([reader])
    report.expect('a missing name is a usage error', done.returncode == 2)
    home.close()


def github_cases(report, adapter):
    home = Home()
    home.secrets('export %s="planted-hub"\n' % HUB)
    done = home.run([sys.executable, '-c', LOAD_TOKEN, home.link(adapter), 'planted-hub'])
    report.expect('github-api.sh reads ~/.secrets through a symlink',
                  done.returncode == 0 and done.stdout.strip() == 'match')
    home.close()

    home = Home()
    home.mcp({'github': (HUB, 'planted-mcp')})
    done = home.run([sys.executable, '-c', LOAD_TOKEN, home.link(adapter), 'planted-mcp'])
    report.expect('github-api.sh never reads .mcp.json',
                  done.returncode != 0 and 'match' not in done.stdout
                  and os.path.join(home.home, '.secrets') in done.stderr)
    home.close()


def gitlab_cases(report, adapter):
    home = Home()
    home.secrets('export %s="planted-lab"\n' % LAB)
    done = home.run(['bash', home.link(adapter), 'current-user'])
    report.expect('gitlab-api.sh sends the ~/.secrets token',
                  done.returncode == 0 and home.sent() == ['PRIVATE-TOKEN: planted-lab', ''])
    home.close()

    home = Home()
    home.mcp({'gitlab': (LAB, 'planted-mcp')})
    done = home.run(['bash', home.link(adapter), 'current-user'])
    report.expect('gitlab-api.sh falls back to .mcp.json',
                  done.returncode == 0 and home.sent() == ['PRIVATE-TOKEN: planted-mcp', ''])
    home.close()

    home = Home()
    done = home.run(['bash', home.link(adapter), 'current-user'])
    report.expect('gitlab-api.sh with no token calls no curl',
                  done.returncode != 0 and home.sent() is None and LAB in done.stderr)
    home.close()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('scripts')
    if not found:
        print(vacuous('scripts'))
        return 1

    print('both forge tokens are read from one line in ~/.secrets, by one reader')
    print()
    passed = failed = 0
    for profile in found:
        scripts = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts')
        report = Report(profile)
        reader = os.path.join(scripts, READER)
        if not os.path.isfile(reader):
            report.expect('ships its own .claude/scripts but no %s' % READER, False)
        else:
            reader_cases(report, reader)
            for name, cases in ((GITHUB_ADAPTER, github_cases), (GITLAB_ADAPTER, gitlab_cases)):
                adapter = os.path.join(scripts, name)
                if os.path.isfile(adapter):
                    cases(report, adapter)
        passed += report.passed
        failed += report.failed

    print()
    if failed:
        print('failed (%d of %d)' % (failed, passed + failed))
        return 1
    print('passed (%d checks across %d discovered profile(s): %s)' % (passed, len(found), ', '.join(found)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
