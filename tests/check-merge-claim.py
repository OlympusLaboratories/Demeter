#!/usr/bin/env python3
"""Drive merge-claim.sh in planted repos: the queue orders, and the holder ref excludes."""

import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import REPO, discover

SCRIPT = os.path.join('.claude', 'scripts', 'merge-claim.sh')

NS = 'merging'

RULES = """check-merge-claim.py - the merge queue is ordered, and the mutex is atomic.

what it checks:

  every profile discovered as shipping its own .claude/scripts is asked for
  merge-claim.sh, and the SHIPPED script is driven against planted bare
  repositories - never read. the property is a relation between what one run
  pushes and what another run is then allowed to do, which no pattern over the
  source establishes.

  per copy:

    help runs with no arguments       exit 0, and it names its own output
                                      shapes, so the house help-discovery rule
                                      reaches it the way it reaches the forge
                                      adapters
    an entry is created once          a second enqueue for the same change
                                      request returns the place already held
                                      and does not deepen the queue. a run
                                      that retries must not take two places.
                                      the two calls are deliberately more than
                                      a second apart: within one second a
                                      mutated enqueue recomputes an IDENTICAL
                                      ref name and pushes the same sha to it,
                                      which git answers "everything
                                      up-to-date" without consulting the
                                      lease - so the dedup is only observable
                                      across a second boundary, and a faster
                                      test passes on an implementation that
                                      duplicates. found by mutation, not by
                                      reading
    the queue is FIFO                 earlier epoch first, and an equal epoch
                                      broken by the lower change request
                                      number - the two keys OLY-337
                                      established, here actually ordering
                                      rather than only tie-breaking
    acquire refuses a latecomer       a run that is not first in the queue
                                      cannot take the mutex, and the refusal
                                      names which change request is ahead
    THE LEASE IS LOAD-BEARING        with the mutex held and the holder's own
                                      queue entry gone, so the contender IS
                                      first, a contender whose sha DESCENDS
                                      from the holder's must still be refused.
                                      this is the one assertion that fails if
                                      --force-with-lease is dropped: a plain
                                      push takes an existing ref by
                                      fast-forward, so a lease-less
                                      implementation passes every other
                                      assertion here and is not a mutex at
                                      all. measured against a real forge
                                      before this was written - the plain push
                                      returned 0 and stole the ref
    release is scoped and idempotent  the holder is dropped only by the run
                                      that holds it, a non-holder's release
                                      leaves it alone, and releasing twice
                                      exits 0. releasing on the way out of a
                                      failure is prescribed, so it must be
                                      safe to call when nothing is held
    prune respects the ttl            an entry older than the ttl goes, a
                                      fresh one stays
    prune clears an orphaned holder   a holder ref matching no live queue
                                      entry is dropped. that is the state a
                                      killed session leaves, and it is the one
                                      no age check on the queue can reach

what it is written against:

  a forge label read back through a filtered issue index was the mutex, and it
  failed at its one job: two runs held it at once and one merged onto a tree
  its pipeline never evaluated. the index lagged a write by 1.3, 2.7 and 6.4
  seconds and reported a released label for a further 1.9 to 3.0, so reading
  "free" against a taken claim was ordinary. a ref push answers atomically and
  ls-remote is not an index.

  a test is owed because check-transform.py compares each copy against its
  COUNTERPART ACROSS PROFILES, so the same regression applied to every copy is
  not drift and nothing else would report it.

  zero discovered copies is an error. that is the one state in which every
  assertion above would pass vacuously.
"""


def run(script, *args, cwd=None):
    proc = subprocess.run([script, *args], capture_output=True, text=True,
                          cwd=cwd)
    rows = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return proc.returncode, rows, proc.stdout, proc.stderr


def git(*args, cwd=None):
    return subprocess.run(['git', *args], capture_output=True, text=True,
                          cwd=cwd)


def plant(base):
    origin = os.path.join(base, 'origin.git')
    git('init', '-q', '--bare', origin)
    clones = {}
    for name in ('a', 'b'):
        path = os.path.join(base, name)
        git('init', '-q', path)
        git('config', 'user.email', f'{name}@x', cwd=path)
        git('config', 'user.name', name, cwd=path)
        git('remote', 'add', 'origin', origin, cwd=path)
        clones[name] = path
    return origin, clones


def commit(path, text):
    with open(os.path.join(path, 'f'), 'a', encoding='utf-8') as handle:
        handle.write(text + '\n')
    git('add', 'f', cwd=path)
    git('commit', '-q', '-m', text, cwd=path)
    return git('rev-parse', 'HEAD', cwd=path).stdout.strip()


def refs(origin, pattern):
    out = git('ls-remote', origin, pattern).stdout.strip()
    found = {}
    for line in out.splitlines():
        sha, ref = line.split('\t')
        found[ref] = sha
    return found


def check_help(problems, label, script):
    code, _, out, _ = run(script, 'help')
    if code != 0:
        problems.append(f'{label}: help exited {code}; it must run with no '
                        f'credentials and no arguments')
        return
    for want in ('json', 'ndjson', 'enqueue', 'acquire', 'release', 'prune'):
        if want not in out:
            problems.append(f'{label}: help does not name {want!r}, so the '
                            f'house help-discovery rule cannot reach it')


def check_single_entry(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'one')
    code, rows, _, err = run(script, 'enqueue', origin, NS, '10', sha,
                             cwd=clones['a'])
    if code != 0 or not rows:
        problems.append(f'{label}: a first enqueue failed ({code}): {err.strip()}')
        return
    first = rows[0]
    if first.get('position') != 1 or first.get('depth') != 1 \
            or first.get('first') is not True:
        problems.append(f'{label}: a first enqueue reported {first}, expected '
                        f'position 1 of depth 1 and first true')
    epoch = first.get('epoch')
    time.sleep(1.1)
    code, rows, _, _ = run(script, 'enqueue', origin, NS, '10', sha,
                           cwd=clones['a'])
    if code != 0 or not rows:
        problems.append(f'{label}: a repeated enqueue for one change request '
                        f'failed; a retrying run must get its place back')
        return
    again = rows[0]
    if again.get('depth') != 1:
        problems.append(f'{label}: a repeated enqueue deepened the queue to '
                        f'{again.get("depth")}; one run must not hold two places')
    if again.get('epoch') != epoch:
        problems.append(f'{label}: a repeated enqueue moved the epoch from '
                        f'{epoch} to {again.get("epoch")}, so a retry loses its '
                        f'place in the order')


def check_order(problems, label, script, base):
    origin, clones = plant(base)
    sha_a = commit(clones['a'], 'a')
    sha_b = commit(clones['b'], 'b')
    run(script, 'enqueue', origin, NS, '40', sha_a, cwd=clones['a'])
    time.sleep(1.1)
    run(script, 'enqueue', origin, NS, '20', sha_b, cwd=clones['b'])
    code, rows, _, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if code != 0 or len(rows) != 2:
        problems.append(f'{label}: queue reported {len(rows)} entries after two '
                        f'enqueues')
        return
    order = [row.get('pr') for row in rows]
    if order != [40, 20]:
        problems.append(f'{label}: queue order is {order}, expected [40, 20] - '
                        f'the earlier epoch must come first even though its '
                        f'change request number is higher, or the queue is '
                        f'ordering on the wrong key')
    code, rows, _, _ = run(script, 'acquire', origin, NS, '20', sha_b,
                           cwd=clones['b'])
    if code == 0:
        problems.append(f'{label}: PR 20 acquired the mutex while PR 40 was '
                        f'ahead of it in the queue')
    elif rows and rows[0].get('first') != 40:
        problems.append(f'{label}: a refused acquire reported first='
                        f'{rows[0].get("first")}, expected 40 so the waiting run '
                        f'knows what it is behind')
    code, _, _, _ = run(script, 'acquire', origin, NS, '40', sha_a,
                        cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: the first entry in the queue could not '
                        f'acquire the mutex')


def check_lease(problems, label, script, base):
    origin, clones = plant(base)
    held = commit(clones['a'], 'held')
    run(script, 'enqueue', origin, NS, '50', held, cwd=clones['a'])
    code, _, _, err = run(script, 'acquire', origin, NS, '50', held,
                          cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: could not set up the lease case - acquire '
                        f'failed: {err.strip()}')
        return
    entry = [ref for ref in refs(origin, f'refs/claims/{NS}/q/*')]
    if len(entry) != 1:
        problems.append(f'{label}: expected one queue entry, found {entry}')
        return
    git('push', origin, '--delete', entry[0], cwd=clones['a'])

    git('fetch', '-q', origin, f'refs/claims/{NS}/holder', cwd=clones['b'])
    git('checkout', '-q', '-B', 'probe', 'FETCH_HEAD', cwd=clones['b'])
    descendant = commit(clones['b'], 'descendant')
    ancestry = git('merge-base', '--is-ancestor', held, descendant,
                   cwd=clones['b'])
    if ancestry.returncode != 0:
        problems.append(f'{label}: could not build a descendant sha, so the '
                        f'lease assertion below would not be testing the '
                        f'fast-forward case at all')
        return
    run(script, 'enqueue', origin, NS, '60', descendant, cwd=clones['b'])
    code, rows, _, _ = run(script, 'queue', origin, NS, cwd=clones['b'])
    if not rows or rows[0].get('pr') != 60:
        problems.append(f'{label}: could not set up the lease case - PR 60 is '
                        f'not first in the queue, so a refusal below would be '
                        f'about the ordering rather than about the mutex')
        return
    code, rows, _, _ = run(script, 'acquire', origin, NS, '60', descendant,
                           cwd=clones['b'])
    if code == 0:
        problems.append(
            f'{label}: PR 60 acquired the mutex while PR 50 still held it. its '
            f'sha descends from the holder\'s, so a plain push takes the ref by '
            f'fast-forward - the mutex is not atomic and two runs can merge at '
            f'once. --force-with-lease with an empty expected value is what '
            f'refuses this')
    holder = refs(origin, f'refs/claims/{NS}/holder')
    if holder.get(f'refs/claims/{NS}/holder') != held:
        problems.append(f'{label}: the holder ref moved off the holding run\'s '
                        f'sha while it still held the mutex')


def check_release(problems, label, script, base):
    origin, clones = plant(base)
    sha_a = commit(clones['a'], 'a')
    sha_b = commit(clones['b'], 'b')
    run(script, 'enqueue', origin, NS, '70', sha_a, cwd=clones['a'])
    run(script, 'acquire', origin, NS, '70', sha_a, cwd=clones['a'])
    run(script, 'enqueue', origin, NS, '80', sha_b, cwd=clones['b'])

    code, rows, _, _ = run(script, 'release', origin, NS, '80', sha_b,
                           cwd=clones['b'])
    if code != 0:
        problems.append(f'{label}: a non-holder could not release its own queue '
                        f'entry')
    elif rows and rows[0].get('held_mutex') is not False:
        problems.append(f'{label}: a non-holder\'s release reported held_mutex '
                        f'{rows[0].get("held_mutex")}; it must not claim to have '
                        f'dropped a mutex it never held')
    holder = refs(origin, f'refs/claims/{NS}/holder')
    if holder.get(f'refs/claims/{NS}/holder') != sha_a:
        problems.append(f'{label}: a non-holder\'s release dropped the holder '
                        f'ref, so any run can free another run\'s mutex')

    code, rows, _, _ = run(script, 'release', origin, NS, '70', sha_a,
                           cwd=clones['a'])
    if code != 0 or not rows or rows[0].get('held_mutex') is not True:
        problems.append(f'{label}: the holder\'s release did not report dropping '
                        f'the mutex: {rows}')
    if refs(origin, f'refs/claims/{NS}/holder'):
        problems.append(f'{label}: the holder ref survived its holder\'s release')
    if refs(origin, f'refs/claims/{NS}/q/*'):
        problems.append(f'{label}: a queue entry survived its run\'s release')

    code, _, _, _ = run(script, 'release', origin, NS, '70', sha_a,
                        cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: a second release exited {code}; releasing on '
                        f'the way out of a failure is prescribed, so it has to '
                        f'be safe when nothing is held')


def check_prune(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    fresh = commit(clones['a'], 'fresh')
    old_epoch = int(time.time()) - 20000
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/q/{old_epoch}-90',
        cwd=clones['a'])
    run(script, 'enqueue', origin, NS, '95', fresh, cwd=clones['a'])

    code, rows, _, _ = run(script, 'prune', origin, NS, '10800',
                           cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: prune exited {code}')
    pruned = [row.get('pr') for row in rows if row.get('pruned')]
    if 90 not in pruned:
        problems.append(f'{label}: prune left a queue entry {20000 - 10800}s '
                        f'past the ttl in place: {rows}')
    if 95 in pruned:
        problems.append(f'{label}: prune dropped a fresh queue entry')
    live = refs(origin, f'refs/claims/{NS}/q/*')
    if any(ref.endswith('-90') for ref in live):
        problems.append(f'{label}: the stale entry is still on the remote after '
                        f'prune reported it')
    if not any(ref.endswith('-95') for ref in live):
        problems.append(f'{label}: prune removed the fresh entry from the remote')


def check_orphaned_holder(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/holder', cwd=clones['a'])
    code, rows, _, _ = run(script, 'prune', origin, NS, '10800', cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: prune exited {code} on an orphaned holder')
    orphans = [row for row in rows if row.get('orphaned_holder')]
    if not orphans:
        problems.append(f'{label}: prune did not report a holder ref matching no '
                        f'queue entry. that is the state a killed session '
                        f'leaves, and no age check on the queue can reach it')
    elif orphans[0].get('pruned') is not True:
        problems.append(f'{label}: prune reported an orphaned holder and did not '
                        f'drop it: {orphans[0]}')
    if refs(origin, f'refs/claims/{NS}/holder'):
        problems.append(f'{label}: the orphaned holder ref survived prune, so a '
                        f'killed session wedges every later merge')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    problems = []
    profiles = discover('scripts')
    driven = 0
    for profile in profiles:
        label = f'{profile}/scripts/merge-claim.sh'
        script = os.path.join(REPO, 'profiles', profile, SCRIPT)
        if not os.path.isfile(script):
            problems.append(f'{label}: no merge-claim.sh, but this profile '
                            f'ships its own scripts directory')
            continue
        if not os.access(script, os.X_OK):
            problems.append(f'{label}: is not executable, so a skill invoking '
                            f'it by path gets a 126')
            continue
        driven += 1
        check_help(problems, label, script)
        for case in (check_single_entry, check_order, check_lease,
                     check_release, check_prune, check_orphaned_holder):
            with tempfile.TemporaryDirectory() as base:
                case(problems, label, script, base)

    if not profiles:
        problems.append('no profile under profiles/ ships its own '
                        '.claude/scripts, so every assertion here would pass '
                        'vacuously')
    elif not driven:
        problems.append(f'{len(profiles)} profile(s) discovered and none shipped '
                        f'a drivable merge-claim.sh, so every assertion here '
                        f'would pass vacuously')

    if problems:
        for problem in problems:
            print(f'  {problem}')
        print(f'{len(problems)} problem(s)')
        return 1
    print(f'ok: merge-claim.sh drove clean in {driven} profile cop'
          f'{"y" if driven == 1 else "ies"} '
          f'({", ".join(profiles)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
