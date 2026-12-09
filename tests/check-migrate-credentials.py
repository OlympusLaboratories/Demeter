#!/usr/bin/env python3
import json
import os
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, 'migrate-credentials.sh')
HUB = 'GITHUB_PERSONAL_ACCESS_TOKEN'
LAB = 'GITLAB_PERSONAL_ACCESS_TOKEN'
UNSET = (HUB, LAB, 'GH_TOKEN', 'GITHUB_TOKEN')
HUB_VALUE = 'planted-hub-value'
LAB_VALUE = 'planted-lab-value'
PLANTED = (HUB_VALUE, LAB_VALUE, 'planted-old-value', 'planted-other-value', 'planted-bad$value')

RULES = """migrate-credentials.sh moves both forge tokens out of .mcp.json, and nothing else

The script copies GITHUB_PERSONAL_ACCESS_TOKEN (mcpServers.github.env) and
GITLAB_PERSONAL_ACCESS_TOKEN (mcpServers.gitlab.env) from ~/.claude/.mcp.json
into ~/.secrets, which is where forge-token.py reads them. Driven against planted
HOMEs only, with every token variable removed from the environment, this asserts:

  the default is a dry run: both files byte-identical, both moves named
  --apply appends export NAME="value" lines, creates ~/.secrets at 600 and
      tightens an existing one to 600, and starts its lines on a fresh line when
      the file did not end in a newline
  a moved key leaves .mcp.json, every other server and key stays, and the file
      is rewritten at 600
  a second --apply changes nothing
  a name ~/.secrets already sets is skipped, and its copy in .mcp.json stays
  ~/.config/nvim/mcp.json present means rdev: both files byte-identical
  a value that cannot be written as export NAME="value", or a .mcp.json that is
      not JSON, exits 1 with both files byte-identical
  no .mcp.json exits 0 and creates no ~/.secrets
  ~/.secrets is parsed, never sourced: a $(touch m) line in it never runs
  an unknown argument is a usage error that changes nothing
  no planted value appears in stdout or stderr on any path, failures included
"""


class Home:
    def __init__(self):
        self.scratch = tempfile.mkdtemp()
        self.home = os.path.join(self.scratch, 'home')
        os.makedirs(os.path.join(self.home, '.claude'))
        self.secrets = os.path.join(self.home, '.secrets')
        self.mcp = os.path.join(self.home, '.claude', '.mcp.json')

    def plant_secrets(self, text, mode=0o600):
        with open(self.secrets, 'w') as handle:
            handle.write(text)
        os.chmod(self.secrets, mode)

    def plant_mcp(self, config):
        with open(self.mcp, 'w') as handle:
            json.dump(config, handle)
        os.chmod(self.mcp, 0o644)

    def read(self, path):
        if not os.path.exists(path):
            return None
        with open(path, 'rb') as handle:
            return handle.read()

    def snapshot(self):
        return self.read(self.secrets), self.read(self.mcp)

    def config(self):
        with open(self.mcp) as handle:
            return json.load(handle)

    def mode(self, path):
        return stat.S_IMODE(os.stat(path).st_mode)

    def run(self, *args):
        environment = {key: value for key, value in os.environ.items() if key not in UNSET}
        environment['HOME'] = self.home
        return subprocess.run([SCRIPT, *args], env=environment, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)

    def close(self):
        subprocess.run(['rm', '-rf', self.scratch], check=False)


def both(extra=None):
    config = {'mcpServers': {
        'github': {'command': 'gh-mcp', 'env': {HUB: HUB_VALUE}},
        'gitlab': {'command': 'gl-mcp', 'env': {LAB: LAB_VALUE, 'GITLAB_API_URL': 'https://example.invalid'}},
        'other': {'command': 'other-mcp', 'env': {'OTHER_TOKEN': 'planted-other-value'}},
    }}
    if extra:
        config['mcpServers']['github']['env'][HUB] = extra
    return config


class Checks:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.outputs = []

    def expect(self, what, ok):
        print('  %s — %s' % ('ok  ' if ok else 'fail', what))
        if ok:
            self.passed += 1
        else:
            self.failed += 1

    def run(self, home, *args):
        done = home.run(*args)
        self.outputs.append(done.stdout + done.stderr)
        return done


def cases(checks):
    home = Home()
    home.plant_mcp(both())
    before = home.snapshot()
    done = checks.run(home)
    checks.expect('the default is a dry run that changes nothing',
                  done.returncode == 0 and home.snapshot() == before)
    checks.expect('and it names both moves',
                  done.stdout.count('would move') == 2 and HUB in done.stdout and LAB in done.stdout)

    done = checks.run(home, '--apply')
    expected = 'export %s="%s"\nexport %s="%s"\n' % (HUB, HUB_VALUE, LAB, LAB_VALUE)
    checks.expect('--apply writes both export lines into a new ~/.secrets at 600',
                  done.returncode == 0 and home.read(home.secrets) == expected.encode()
                  and home.mode(home.secrets) == 0o600)
    config = home.config()
    checks.expect('and removes only the moved keys from .mcp.json, rewritten at 600',
                  config == {'mcpServers': {
                      'github': {'command': 'gh-mcp', 'env': {}},
                      'gitlab': {'command': 'gl-mcp', 'env': {'GITLAB_API_URL': 'https://example.invalid'}},
                      'other': {'command': 'other-mcp', 'env': {'OTHER_TOKEN': 'planted-other-value'}},
                  }} and home.mode(home.mcp) == 0o600)

    before = home.snapshot()
    done = checks.run(home, '--apply')
    checks.expect('a second --apply changes nothing', done.returncode == 0 and home.snapshot() == before)
    home.close()

    home = Home()
    home.plant_secrets('export OTHER="x"', mode=0o644)
    home.plant_mcp(both())
    done = checks.run(home, '--apply')
    checks.expect('an existing ~/.secrets keeps its lines, gains ours on fresh lines, and is tightened to 600',
                  done.returncode == 0 and home.read(home.secrets) == ('export OTHER="x"\n' + expected).encode()
                  and home.mode(home.secrets) == 0o600)
    home.close()

    home = Home()
    home.plant_secrets('export %s="planted-old-value"\n' % HUB)
    home.plant_mcp(both())
    done = checks.run(home, '--apply')
    config = home.config()
    checks.expect('a name ~/.secrets already sets is skipped and left in .mcp.json',
                  done.returncode == 0 and 'left in place' in done.stdout
                  and home.read(home.secrets) == ('export %s="planted-old-value"\nexport %s="%s"\n'
                                                  % (HUB, LAB, LAB_VALUE)).encode()
                  and config['mcpServers']['github']['env'] == {HUB: HUB_VALUE}
                  and LAB not in config['mcpServers']['gitlab']['env'])
    home.close()

    home = Home()
    os.makedirs(os.path.join(home.home, '.config', 'nvim'))
    with open(os.path.join(home.home, '.config', 'nvim', 'mcp.json'), 'w') as handle:
        handle.write('{}')
    home.plant_mcp(both())
    before = home.snapshot()
    done = checks.run(home, '--apply')
    checks.expect('an rdev box leaves both files alone', done.returncode == 0 and home.snapshot() == before)
    home.close()

    home = Home()
    home.plant_mcp(both(extra='planted-bad$value'))
    before = home.snapshot()
    done = checks.run(home, '--apply')
    checks.expect('a value that cannot be written as export NAME="value" exits 1 and changes nothing',
                  done.returncode == 1 and home.snapshot() == before)
    home.close()

    home = Home()
    with open(home.mcp, 'w') as handle:
        handle.write('{"mcpServers": {"github": ')
    before = home.snapshot()
    done = checks.run(home, '--apply')
    checks.expect('a .mcp.json that is not JSON exits 1 and changes nothing',
                  done.returncode == 1 and home.snapshot() == before)
    home.close()

    home = Home()
    done = checks.run(home, '--apply')
    checks.expect('no .mcp.json exits 0 and creates no ~/.secrets',
                  done.returncode == 0 and home.snapshot() == (None, None))
    home.close()

    home = Home()
    marker = os.path.join(home.scratch, 'ran')
    home.plant_secrets('export OTHER="$(touch %s)"\n' % marker)
    home.plant_mcp(both())
    done = checks.run(home, '--apply')
    checks.expect('~/.secrets is parsed, never sourced', done.returncode == 0 and not os.path.exists(marker))
    home.close()

    home = Home()
    home.plant_mcp(both())
    before = home.snapshot()
    done = checks.run(home, '--bogus')
    checks.expect('an unknown argument is a usage error that changes nothing',
                  done.returncode == 2 and home.snapshot() == before)
    home.close()

    leaked = [value for value in PLANTED for output in checks.outputs if value in output]
    checks.expect('no planted value appears in stdout or stderr on any path', not leaked)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0
    if not os.access(SCRIPT, os.X_OK):
        print('fail — %s is missing or not executable' % SCRIPT)
        return 1
    print('migrate-credentials.sh moves both forge tokens out of .mcp.json, and nothing else')
    print()
    checks = Checks()
    cases(checks)
    print()
    if checks.failed:
        print('failed (%d of %d)' % (checks.failed, checks.passed + checks.failed))
        return 1
    print('passed (%d checks)' % checks.passed)
    return 0


if __name__ == '__main__':
    sys.exit(main())
