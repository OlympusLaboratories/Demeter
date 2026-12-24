#!/usr/bin/env python3
import contextlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

HOOK = 'link-worktree-session.py'

RULES = """a session start removes dead links to skills this repo no longer ships

Deleting or renaming a skill leaves its link in ~/.claude/skills until the
installer runs, and nothing runs the installer on a Mac after a pull. The hook
that already runs at SessionStart is itself a link into the repo, so a pull
updates it and the next session clears the link.

Every profile that ships its own .claude/hooks has its copy driven end to end,
from a planted checkout and a planted HOME:

  removed   a link into the checkout's profiles/ whose target is gone
  removed   a link into it whose target is a directory with no SKILL.md, and
            the files left in that directory stay
  kept      a live skill, a link to a file, a real directory with no SKILL.md,
            a dead link into the checkout but outside profiles/, and a dead
            link to anywhere else
  kept      a link to a skill whose directory cannot be read, and the dead
            links beside it still go
  kept      everything, on any event but SessionStart
  kept      everything, when the hook is a copy rather than a link into a
            checkout, since it then cannot tell which links are its own

Every run exits 0. A ~/.claude/skills that cannot be listed never stops the
same run from linking a worktree's transcripts to its main checkout. The two
unreadable cases are reported as skipped when run as root, which ignores modes.
"""

DEAD = ('gone', 'leftover')
KEPT = ('live', 'AGENTS.md', 'own', 'vendor', 'elsewhere')
UNREADABLE = ('kept: a skill whose directory cannot be read',
              'linked: a worktree, with a skills directory that cannot be listed')


class Planted:
    def __init__(self, hook):
        self.scratch = tempfile.mkdtemp()
        base = os.path.realpath(self.scratch)
        self.checkout = os.path.join(base, 'checkout')
        self.home = os.path.join(base, 'home')
        self.skills = os.path.join(self.home, '.claude', 'skills')
        shipped = os.path.join(self.checkout, 'profiles', 'planted', '.claude')
        self.hook = os.path.join(shipped, 'hooks', HOOK)
        self.left = os.path.join(shipped, 'skills', 'leftover', 'notes.md')
        for path in (os.path.join(shipped, 'skills', 'live', 'SKILL.md'),
                     os.path.join(shipped, 'skills', 'AGENTS.md'),
                     self.left,
                     os.path.join(self.skills, 'own', 'notes.md')):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w') as handle:
                handle.write('planted\n')
        os.makedirs(os.path.dirname(self.hook))
        shutil.copy(hook, self.hook)
        for name in ('gone', 'leftover', 'live', 'AGENTS.md'):
            os.symlink(os.path.join(shipped, 'skills', name), os.path.join(self.skills, name))
        os.symlink(os.path.join(self.checkout, '_vendor', 'gone'), os.path.join(self.skills, 'vendor'))
        os.symlink(os.path.join(base, 'nowhere'), os.path.join(self.skills, 'elsewhere'))
        self.installed = os.path.join(self.home, '.claude', 'hooks', HOOK)
        os.makedirs(os.path.dirname(self.installed))

    def run(self, event, cwd=None):
        payload = json.dumps({'hook_event_name': event, 'cwd': cwd or self.home})
        return subprocess.run([sys.executable, self.installed], input=payload, text=True,
                              capture_output=True, env=dict(os.environ, HOME=self.home))

    def git(self, *args):
        subprocess.run(('git', '-c', 'user.name=p', '-c', 'user.email=p') + args, check=True,
                       capture_output=True, env=dict(os.environ, HOME=self.home))

    def worktree(self):
        main, linked = (os.path.join(self.home, name) for name in ('main', 'linked'))
        self.git('init', '-q', main)
        self.git('-C', main, 'commit', '--allow-empty', '-qm', 'first')
        self.git('-C', main, 'worktree', 'add', '-q', '--detach', linked)
        return linked

    def linked_projects(self):
        projects = os.path.join(self.home, '.claude', 'projects')
        return [entry for entry in os.scandir(projects) if entry.is_symlink()] if os.path.isdir(projects) else []

    def present(self):
        return sorted(os.listdir(self.skills))

    def close(self):
        shutil.rmtree(self.scratch)


@contextlib.contextmanager
def unreadable(path):
    mode = stat.S_IMODE(os.stat(path).st_mode)
    os.chmod(path, 0)
    try:
        yield
    finally:
        os.chmod(path, mode)


def cases(hook):
    planted = Planted(hook)
    os.symlink(planted.hook, planted.installed)
    everything = sorted(DEAD + KEPT)
    done = planted.run('Stop')
    yield 'another event removes nothing', done.returncode == 0 and planted.present() == everything
    done = planted.run('SessionStart')
    yield 'a session start exits 0', done.returncode == 0
    for name in DEAD:
        yield 'removed: %s' % name, name not in planted.present()
    for name in KEPT:
        yield 'kept: %s' % name, name in planted.present()
    yield 'the leftover file stays', os.path.isfile(planted.left)
    planted.close()

    copied = Planted(hook)
    shutil.copy(copied.hook, copied.installed)
    done = copied.run('SessionStart')
    yield 'a copied hook removes nothing', done.returncode == 0 and copied.present() == everything
    copied.close()

    if os.geteuid() == 0:
        for label in UNREADABLE:
            yield label, None
        return

    locked = Planted(hook)
    os.symlink(locked.hook, locked.installed)
    with unreadable(os.path.join(os.path.dirname(os.path.dirname(locked.hook)), 'skills', 'live')):
        done = locked.run('SessionStart')
    yield UNREADABLE[0], done.returncode == 0 and locked.present() == sorted(KEPT)
    locked.close()

    unlisted = Planted(hook)
    os.symlink(unlisted.hook, unlisted.installed)
    linked = unlisted.worktree()
    with unreadable(unlisted.skills):
        done = unlisted.run('SessionStart', linked)
    yield UNREADABLE[1], done.returncode == 0 and len(unlisted.linked_projects()) == 1
    unlisted.close()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('hooks')
    if not found:
        print(vacuous('hooks'))
        return 1

    print('a session start removes dead links to skills this repo no longer ships')
    print()
    passed = failed = skipped = 0
    for profile in found:
        hook = os.path.join(REPO, 'profiles', profile, '.claude', 'hooks', HOOK)
        results = cases(hook) if os.path.isfile(hook) else [('ships %s' % HOOK, False)]
        for label, held in results:
            if held is None:
                print('  skip  %s: %s (root ignores file modes)' % (profile, label))
                skipped += 1
                continue
            print('  %-5s %s: %s' % ('ok' if held else 'FAIL', profile, label))
            passed += held
            failed += not held

    print()
    if failed:
        print('failed (%d of %d)' % (failed, passed + failed))
        return 1
    print('passed (%d checks, %d skipped, across %d discovered profile(s): %s)'
          % (passed, skipped, len(found), ', '.join(found)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
