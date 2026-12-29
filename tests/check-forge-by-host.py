#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO, discover, vacuous

RULES = """tests/check-forge-by-host.py

  skill-env.sh applies environment.json's by_host.<host> block only in a
  repository whose default remote points at that host, and everywhere else
  prints exactly what it printed before by_host existed.

  every profile's skill-env.sh is driven against a planted HOME and planted
  repositories, with the user's and the system's git config shut out:

    - in a clone of github.com, over ssh and over https, the block wins over
      the flat config, an empty string in the block is kept, and check
      prints a host line.
    - a block that sets every fix_* key to a value other than the profile's
      leaves every fix_* value in json unchanged, while forge from the same
      block still applies: skill defaults belong to the profile, never to
      the forge.
    - in a clone of another host and in a directory outside any repository,
      json is byte-identical to the output with no by_host at all, and check
      prints no host line.
    - a by_host that is not an object exits 0, names by_host on stderr, and
      leaves the flat config in force.
    - get api_script prints a path with ~ expanded, because a command
      substitution does not expand a leading ~ and the skills run the helper
      as $(skill-env.sh get api_script).

  a profile whose own default forge is not github must still be able to work
  a GitHub repository: its scripts/ ships an executable github-api.sh, and the
  SKILL.md of fix-feedback and of changes-explain each names the github.md
  beside it, which must resolve - the drift check skips a dangling link without
  a word - and must name github-api.sh.

  zero discovered profiles is an error, since every assertion would pass
  vacuously.
"""

ORIGINS = {
    'github over ssh': 'git@github.com:o/r.git',
    'github over https': 'https://github.com/o/r.git',
    'another host': 'git@gitlab.example.com:g/p.git',
}
GITHUB = ('github over ssh', 'github over https')
FLAT = {'forge': 'gitlab', 'review_job': 'flat-job'}
BLOCK = {'forge': 'github', 'review_job': '', 'api_script': '~/.claude/scripts/github-api.sh'}
HANDOVERS = ('fix-feedback', 'changes-explain')
FIX_KEYS = ('fix_quick_description', 'fix_review', 'fix_merge', 'fix_autopilot',
            'fix_branch', 'fix_diagram', 'fix_ping', 'fix_spec', 'fix_approve_plan', 'fix_max_rounds')


def differ(value):
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    return f'{value}-other'


class Sandbox:
    def __init__(self, root):
        self.home = os.path.join(root, 'home')
        os.makedirs(os.path.join(self.home, '.claude'))
        gitconfig = os.path.join(root, 'gitconfig')
        open(gitconfig, 'w').close()
        self.env = dict(os.environ, HOME=self.home, GIT_CONFIG_GLOBAL=gitconfig,
                        GIT_CONFIG_NOSYSTEM='1', GIT_CEILING_DIRECTORIES=root)
        self.dirs = {}
        for label, url in ORIGINS.items():
            path = os.path.join(root, label.replace(' ', '-'))
            self.git('init', '-q', path)
            self.git('-C', path, 'remote', 'add', 'origin', url)
            self.dirs[label] = path
        self.dirs['no repository'] = os.path.join(root, 'plain')
        os.makedirs(self.dirs['no repository'])

    def git(self, *args):
        subprocess.run(['git', *args], env=self.env, check=True, capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=30)

    def configure(self, config):
        with open(os.path.join(self.home, '.claude', 'environment.json'), 'w') as handle:
            json.dump(config, handle)

    def run(self, script, where, *args):
        done = subprocess.run([script, *args], cwd=self.dirs[where], env=self.env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=30)
        return done.returncode, done.stdout, done.stderr


def check_overlay(profile, sandbox, problems):
    script = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'skill-env.sh')
    label = f'{profile} skill-env.sh'

    for where in GITHUB:
        sandbox.configure(dict(FLAT, by_host={'github.com': BLOCK}))
        code, out, err = sandbox.run(script, where, 'json')
        config = json.loads(out) if code == 0 else {}
        if config.get('forge') != 'github':
            problems.append(f'{label}: in a clone of {where} the by_host block did not '
                            f'apply (exit {code}, forge {config.get("forge")!r}) {err.strip()}')
        if config.get('review_job') != '':
            problems.append(f'{label}: in a clone of {where} an empty string in the block '
                            f'was dropped (review_job {config.get("review_job")!r})')
        code, out, err = sandbox.run(script, where, 'check')
        if 'host: github.com' not in out.splitlines():
            problems.append(f'{label}: check in a clone of {where} printed no '
                            f'"host: github.com" line')
        code, out, err = sandbox.run(script, where, 'get', 'api_script')
        expected = os.path.join(sandbox.home, '.claude', 'scripts', 'github-api.sh')
        if out.strip() != expected:
            problems.append(f'{label}: get api_script in a clone of {where} printed '
                            f'{out.strip()!r}, expected {expected!r}')

    sandbox.configure(FLAT)
    code, out, err = sandbox.run(script, 'github over ssh', 'json')
    plain = json.loads(out) if code == 0 else {}
    missing = [key for key in FIX_KEYS if key not in plain]
    if missing:
        problems.append(f'{label}: json printed no {", ".join(missing)} (exit {code})')
    else:
        block = dict(BLOCK, **{key: differ(plain[key]) for key in FIX_KEYS})
        sandbox.configure(dict(FLAT, by_host={'github.com': block}))
        code, out, err = sandbox.run(script, 'github over ssh', 'json')
        overlaid = json.loads(out) if code == 0 else {}
        changed = sorted(key for key in plain
                         if key.startswith('fix_') and overlaid.get(key) != plain[key])
        if changed or overlaid.get('forge') != 'github':
            problems.append(f'{label}: a github.com block carrying fix_* keys changed '
                            f'{changed or "none"} and left forge {overlaid.get("forge")!r} '
                            f'(exit {code}); fix_* defaults belong to the profile')

    for where in ('another host', 'no repository'):
        sandbox.configure(FLAT)
        plain = sandbox.run(script, where, 'json')
        sandbox.configure(dict(FLAT, by_host={'github.com': BLOCK}))
        overlaid = sandbox.run(script, where, 'json')
        if overlaid != plain:
            problems.append(f'{label}: in {where}, json with a github.com block differs '
                            f'from json without one')
        code, out, err = sandbox.run(script, where, 'check')
        if any(line.startswith('host:') for line in out.splitlines()):
            problems.append(f'{label}: check in {where} printed a host line')
        code, out, err = sandbox.run(script, where, 'get', 'api_script')
        if code != 0 or out.startswith('~'):
            problems.append(f'{label}: get api_script in {where} printed {out.strip()!r} '
                            f'(exit {code}); a leading ~ never expands in $(...)')

    sandbox.configure(FLAT)
    plain = sandbox.run(script, 'github over ssh', 'json')
    sandbox.configure(dict(FLAT, by_host='github.com'))
    code, out, err = sandbox.run(script, 'github over ssh', 'json')
    if code != 0 or 'by_host' not in err or out != plain[1]:
        problems.append(f'{label}: a by_host that is not an object gave exit {code}, '
                        f'stderr {err.strip()!r}; expected exit 0, by_host named and the '
                        f'flat config in force')


def default_forge(profile, sandbox):
    script = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'skill-env.sh')
    sandbox.configure({})
    code, out, err = sandbox.run(script, 'no repository', 'get', 'forge')
    return out.strip() if code == 0 else None


def check_handover(profile, sandbox, problems):
    forge = default_forge(profile, sandbox)
    if forge is None:
        problems.append(f'{profile}: skill-env.sh get forge failed')
        return
    if forge == 'github':
        return
    claude = os.path.join(REPO, 'profiles', profile, '.claude')
    adapter = os.path.join(claude, 'scripts', 'github-api.sh')
    if not os.access(adapter, os.X_OK):
        problems.append(f'{profile}: its default forge is {forge}, so a github.com '
                        f'clone routes to scripts/github-api.sh, which it does not ship '
                        f'as an executable')
    for name in HANDOVERS:
        check_handover_skill(profile, forge, os.path.join(claude, 'skills', name), problems)


def check_handover_skill(profile, forge, folder, problems):
    name = os.path.basename(folder)
    try:
        with open(os.path.join(folder, 'SKILL.md'), encoding='utf-8') as handle:
            skill = handle.read()
    except OSError as error:
        problems.append(f'{profile}: cannot read {name}/SKILL.md ({error.strerror})')
        return
    if f'{name}/github.md' not in skill:
        problems.append(f'{profile}: its default forge is {forge} and {name}/SKILL.md '
                        f'does not hand a GitHub repository over to {name}/github.md')
    try:
        with open(os.path.join(folder, 'github.md'), encoding='utf-8') as handle:
            target = handle.read()
    except OSError as error:
        problems.append(f'{profile}: skills/{name}/github.md cannot be read ({error.strerror})')
        return
    if 'github-api.sh' not in target:
        problems.append(f'{profile}: skills/{name}/github.md does not name github-api.sh')


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-forge-by-host.py [rules]', file=sys.stderr)
        return 2
    profiles = discover('scripts', 'skills')
    if not profiles:
        print(f'FAIL  {vacuous("scripts", "skills")}', file=sys.stderr)
        return 1
    problems = []
    with tempfile.TemporaryDirectory() as root:
        sandbox = Sandbox(os.path.realpath(root))
        for profile in profiles:
            before = len(problems)
            check_overlay(profile, sandbox, problems)
            check_handover(profile, sandbox, problems)
            if len(problems) == before:
                print(f'ok  {profile}: by_host applies only on its host, and a GitHub '
                      f'repository has an adapter, a fix-feedback and a changes-explain')
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
