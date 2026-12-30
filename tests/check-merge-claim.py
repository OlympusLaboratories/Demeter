#!/usr/bin/env python3
"""Drive merge-claim.sh in planted repos: the queue orders, and the holder ref excludes."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import REPO, discover

SCRIPT = os.path.join('.claude', 'scripts', 'merge-claim.sh')

NS = 'merging'

TTL = '10800'

RACE_SHIM = """#!/bin/sh
if [ "$1" = ls-remote ] && [ -f "$RACE_TRIGGER" ]; then
    case "$3" in
        refs/claims/*/holder)
            rm -f "$RACE_TRIGGER"
            "$REAL_GIT" push -q "$2" "$RACE_SHA:$RACE_ENTRY" "$RACE_SHA:$3" >/dev/null 2>&1
            ;;
    esac
fi
exec "$REAL_GIT" "$@"
"""

REREAD_FAIL_SHIM = """#!/bin/sh
if [ "$1" = ls-remote ]; then
    case "$3" in
        refs/claims/*/q/*)
            if [ -f "$FAIL_SEEN" ]; then
                touch "$FAIL_FIRED"
                exit 1
            fi
            touch "$FAIL_SEEN"
            ;;
    esac
fi
exec "$REAL_GIT" "$@"
"""

PUSH_FAIL_SHIM = """#!/bin/sh
case "$1 $3" in
    "push "*:refs/claims/*/holder)
        [ "$PUSH_MODE" = landed ] && "$REAL_GIT" "$@" >/dev/null 2>&1
        echo 'fatal: planted push failure' >&2
        exit 128
        ;;
    "ls-remote "refs/claims/*/holder)
        [ "$PUSH_MODE" = offline ] && exit 128
        ;;
esac
exec "$REAL_GIT" "$@"
"""

STALL_SHIM = """#!/bin/sh
case "$1 $3" in
    "push "*:refs/claims/*/q/*)
        if [ -f "$STALL_TRIGGER" ]; then
            rm -f "$STALL_TRIGGER"
            export PATH="$REAL_PATH"
            "$CLAIM" enqueue "$2" "$CLAIM_NS" 10 "$STALL_HEAD" >/dev/null
            "$CLAIM" acquire "$2" "$CLAIM_NS" 10 >/dev/null
        fi
        ;;
esac
exec "$REAL_GIT" "$@"
"""

FETCH_FAIL_SHIM = """#!/bin/sh
case "$1" in
    fetch)
        echo 'fatal: planted fetch failure' >&2
        exit 128
        ;;
    push)
        touch "$PUSHED"
        ;;
esac
exec "$REAL_GIT" "$@"
"""

DATE_SHIM = """#!/bin/sh
echo "$FAKE_NOW"
"""

RULES = """check-merge-claim.py - the merge queue is ordered, and the mutex is atomic.

what it checks:

  every profile discovered as shipping its own .claude/scripts is asked for
  merge-claim.sh, and the SHIPPED script is driven against planted bare
  repositories - never read. the property is a relation between what one run
  pushes and what another run is then allowed to do, which no pattern over the
  source establishes.

  THE HOLDER IS KEYED ON THE QUEUE ENTRY, NOT ON A HEAD. that is the defect
  this file was rewritten against, and it is why several assertions below look
  redundant and are not. acquire used to store the caller's head sha, and the
  merge sequence moves the head between acquire and release - it fetches the
  base, merges it and pushes. so release's lease was computed against a value
  that had moved, the push was refused, the mutex stayed held, and release
  reported success and exited 0. the queue entry's sha is written once at
  enqueue and never moves, so it is the only stable identity available, and
  acquire and release therefore take NO sha argument at all. a value the caller
  cannot supply is a value the caller cannot supply wrongly.

  per copy:

    help runs with no arguments       exit 0, and it names its own output
                                      shapes, so the house help-discovery rule
                                      reaches it the way it reaches the forge
                                      adapters
    every line of output parses       run() counts lines it could not parse and
                                      every case asserts that count is zero. a
                                      parser that silently skipped them let a
                                      subcommand print nothing, or print
                                      invalid JSON, and still pass
    an argument is validated          a non-numeric pr and a non-hex sha are
                                      refused with exit 2 and a JSON error,
                                      rather than interpolated into the output.
                                      so the only arbitrary text that needs an
                                      escape into JSON is git's own message. a
                                      head this clone lacks is refused too, with
                                      a JSON error, since no entry can be made
                                      from it
    an entry is created once          a second enqueue for the same change
                                      request returns the place already held
                                      and does not deepen the queue. the two
                                      calls are deliberately more than a second
                                      apart: within one second a duplicating
                                      implementation recomputes an IDENTICAL
                                      ref name and pushes the same sha, which
                                      git answers "everything up-to-date"
                                      without consulting the lease - so the
                                      dedup is only observable across a second
                                      boundary. found by mutation
    the queue is FIFO                 earlier epoch first, and - driven
                                      separately, in ONE second so the epochs
                                      really are equal - an equal epoch broken
                                      by the lower change request number. every
                                      other fixture sleeps, so without that case
                                      the secondary sort key is never exercised
    acquire refuses a latecomer       a run that is not first in the queue
                                      cannot take the mutex, and the refusal
                                      names which change request is ahead
    acquire refuses without an entry  the invariant below depends on it
    THE LEASE IS LOAD-BEARING         with the mutex held and the holder's own
                                      queue entry gone, so the contender IS
                                      first, a contender whose head DESCENDS
                                      from the holder's must still be
                                      refused. this is the one assertion that
                                      fails if --force-with-lease is dropped: a
                                      plain push takes an existing ref by
                                      fast-forward, so a lease-less
                                      implementation passes every other
                                      assertion here and is not a mutex at all.
                                      measured against a real forge before this
                                      was written - the plain push returned 0
                                      and stole the ref. the refusal must also
                                      say that another run holds the mutex, or
                                      an acquire that always reports the push
                                      error would pass
    a refused push is not a holder    with no holder ref and a remote whose
                                      pre-receive hook refuses the push, acquire
                                      must give the hook's text, quotes and
                                      backslash included, and must not say that
                                      another run holds the mutex. it said so
                                      for every failed push, so a run waited for
                                      a holder that did not exist. the hook also
                                      prints a Latin-1 byte, and the output must
                                      still decode as UTF-8
    a decoy branch is not a holder    ls-remote matches the end of a ref name, so
                                      a branch whose name ends in the holder ref
                                      is listed for it. queue must not report
                                      that branch as a holder
    nor is a push with no rival       a git shim on PATH fails the push in two
                                      ways. offline fails the holder read too,
                                      and the push error is still what acquire
                                      reports. landed creates the ref and then
                                      fails, so the holder is this run itself:
                                      acquire must not call it another run, and
                                      a second acquire must exit 0
    a shared head is two entries      two change requests can have one head
                                      commit. the entry's value was that commit,
                                      so with PR 10 holding and PR 20 ahead of it
                                      on the same commit, PR 20's acquire pushed
                                      the value the holder ref already had, git
                                      answered "everything up-to-date" and both
                                      runs held the mutex. acquire must refuse
                                      and say another run holds it, queue must
                                      mark PR 10 alone and still print the shared
                                      head as sha for both, and pruning or
                                      releasing PR 20 must leave the mutex. a
                                      `date` shim on PATH sets the time of every
                                      call, so no real delay changes the order or
                                      the ages
    a slow enqueue keeps the holder   two runs of one change request enqueue at
                                      one head, and a git shim on PATH makes the
                                      first stall before its push while the
                                      second enqueues and acquires. the first
                                      then deletes the second's entry as the
                                      duplicate, so its own entry must carry the
                                      same value or prune drops a live holder as
                                      abandoned. a value that named the epoch
                                      failed this
    another clone can acquire         the entry's object exists only where
                                      enqueue ran, so a run that continues in
                                      another clone has nothing to push. acquire
                                      fetches it first, and the holder must be
                                      that entry's value. when a git shim on PATH
                                      fails the fetch, acquire must give git's
                                      message and push nothing: the push would
                                      only say bad object
    an abandoned holder shows a head  queue and prune print the head under a
                                      holder that has no entry, not the tag's own
                                      id, which the queue page would show as a
                                      commit. prune still deletes the holder,
                                      whose lease needs the tag's id
    the holder reads as holding       queue's `holding` flag is asserted true
                                      for the real holder AFTER ITS HEAD MOVED,
                                      which is the case the old keying got
                                      backwards. nothing read this field before,
                                      so it could have been constant-true and
                                      the suite still passed - and the merge
                                      sequence consults exactly this field
                                      before merging
    release works after a head move   the legitimate holder releases having
                                      moved its head since acquire, and the
                                      holder ref is gone afterwards. this is the
                                      shipped critical defect, driven
    release reports truthfully        driven against a remote whose
                                      pre-receive hook refuses every push, so
                                      the delete really is refused and the
                                      setup pushes still land because the hook
                                      goes in after acquire. receive.denyDeletes
                                      was tried first and did not block it, and
                                      the case's own setup guard caught that
                                      rather than passing vacuously: release
                                      must exit non-zero
                                      and report released false with
                                      held_mutex true. reporting released:true
                                      there is what turned a stranded mutex
                                      into a silent one. no other fixture
                                      reaches that branch, because in all of
                                      them the delete succeeds - found by
                                      mutation, which deleted the branch and
                                      passed
    release is scoped and idempotent  a non-holder's release leaves the holder
                                      alone and reports held_mutex false, and
                                      releasing twice exits 0. releasing on the
                                      way out of a failure is prescribed, so it
                                      has to be safe when nothing is held
    an unreadable queue is not empty  against an unreachable remote every
                                      subcommand exits non-zero, prune deletes
                                      nothing, and the error SAYS the queue
                                      could not be read. that last clause is
                                      the assertion: an implementation which
                                      treats the failed read as an empty queue
                                      also exits non-zero here, by reporting
                                      that the change request is simply not
                                      queued - so a bare exit-code check passes
                                      on it. found by mutation
    prune respects the ttl            an entry older than the ttl goes, a fresh
                                      one stays
    prune clears a dead holder        the real killed-session state is the
                                      holder ref AND its own queue entry, both
                                      aged out. prune drops them together - the
                                      ref first, so a partial failure cannot
                                      leave an entry with no holder
    prune spares a live holder        a holder inside the ttl keeps both its ref
                                      and its entry, even though its head has
                                      moved. ageing out the holder's entry while
                                      leaving its ref is what manufactured the
                                      abandoned state whose deletion has no age
                                      gate
    prune clears an abandoned holder  a holder ref matching no entry is dropped.
                                      that state is reachable only by a failure
                                      between release's two pushes, which is why
                                      it needs no age gate - the invariant below
                                      is what makes that sound
    a racing holder is not abandoned  the queue and the holder are two ls-remote
                                      calls, so a run that enqueues and acquires
                                      between them is a live holder missing from
                                      the first snapshot. a git shim on PATH
                                      lands exactly those two pushes at the
                                      holder read, and prune must keep the holder
                                      and queue must list it as holding rather
                                      than abandoned. the shipped script before
                                      the fix deleted it, so two merge sequences
                                      interleaved. the queue is re-read after the
                                      holder whenever the first read lacks it,
                                      and only a holder absent from both reads is
                                      abandoned
    a failed re-read fails closed     a holder with no entry triggers that
                                      re-read, and a git shim on PATH fails it
                                      while letting the first queue read and the
                                      holder read through. prune and queue must
                                      exit non-zero and say the queue could not
                                      be read, prune must leave the holder and
                                      an aged entry in place, and nothing may
                                      read as abandoned or pruned. falling back
                                      to the first snapshot instead passed every
                                      other case here - found by mutation

  the invariant, which three of those assertions exist to protect: a live holder
  always has its own queue entry. acquire refuses without one, release drops the
  holder before the entry, and prune never drops a holder's entry without
  dropping its ref in the same pass.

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


def run(script, *args, cwd=None, env=None):
    proc = subprocess.run([script, *args], capture_output=True, text=True,
                          cwd=cwd, env=env)
    rows, unparsed = [], 0
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            unparsed += 1
    return proc.returncode, rows, unparsed, proc.stderr


def parsed(problems, label, case, code, rows, unparsed, want_rows=True):
    if unparsed:
        problems.append(f'{label}: {case}: {unparsed} line(s) of output were '
                        f'not valid JSON, so nothing downstream can read them')
    if want_rows and not rows:
        problems.append(f'{label}: {case}: printed no JSON at all (exit {code})')
    return not unparsed and (rows or not want_rows)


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
    out = git('ls-remote', '--refs', origin, pattern).stdout.strip()
    found = {}
    for line in out.splitlines():
        sha, ref = line.split('\t')
        found[ref] = sha
    return found


def holder_of(origin):
    return refs(origin, f'refs/claims/{NS}/holder').get(
        f'refs/claims/{NS}/holder')


def entry_of(origin, pr):
    return next((sha for ref, sha in
                 refs(origin, f'refs/claims/{NS}/q/*').items()
                 if ref.endswith(f'-{pr}')), None)


def check_help(problems, label, script):
    proc = subprocess.run([script, 'help'], capture_output=True, text=True)
    if proc.returncode != 0:
        problems.append(f'{label}: help exited {proc.returncode}; it must run '
                        f'with no credentials and no arguments')
        return
    for want in ('json', 'ndjson', 'enqueue', 'acquire', 'release', 'prune'):
        if want not in proc.stdout:
            problems.append(f'{label}: help does not name {want!r}, so the '
                            f'house help-discovery rule cannot reach it')


def check_arg_validation(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'one')
    for case, args in (
            ('a non-numeric pr', ('enqueue', origin, NS, 'abc', sha)),
            ('a non-hex sha', ('enqueue', origin, NS, '10', 'zzzz999')),
            ('a short sha', ('enqueue', origin, NS, '10', 'abc')),
            ('a head this clone lacks', ('enqueue', origin, NS, '10', 'deadbeef')),
            ('a non-numeric ttl', ('prune', origin, NS, 'soon')),
    ):
        code, rows, unparsed, _ = run(script, *args, cwd=clones['a'])
        parsed(problems, label, case, code, rows, unparsed)
        if code == 0:
            problems.append(f'{label}: {case} was accepted; an unvalidated '
                            f'field is interpolated straight into the JSON')
        elif rows and 'error' not in rows[0]:
            problems.append(f'{label}: {case} was refused without an error '
                            f'key: {rows[0]}')


def check_unreadable_queue(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'one')
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'])
    before = refs(origin, f'refs/claims/{NS}/q/*')
    gone = os.path.join(base, 'no-such-remote.git')
    for case, args in (
            ('queue', ('queue', gone, NS)),
            ('acquire', ('acquire', gone, NS, '10')),
            ('release', ('release', gone, NS, '10')),
            ('prune', ('prune', gone, NS, '0')),
    ):
        code, rows, unparsed, _ = run(script, *args, cwd=clones['a'])
        parsed(problems, label, f'{case} on an unreachable remote', code,
               rows, unparsed)
        if code == 0:
            problems.append(
                f'{label}: {case} exited 0 against an unreachable remote, so a '
                f'failed read is indistinguishable from an empty queue - which '
                f'is how prune comes to revoke a live holder')
        elif 'could not read the queue' not in str(rows):
            problems.append(
                f'{label}: {case} failed against an unreachable remote without '
                f'saying the queue could not be read: {rows}. a non-zero exit '
                f'is not enough on its own - an implementation that treats the '
                f'failed read as an EMPTY queue also exits non-zero here, by '
                f'reporting that this change request is simply not queued, '
                f'which is the conflation that lets prune act on nothing')
    after = refs(origin, f'refs/claims/{NS}/q/*')
    if after != before:
        problems.append(f'{label}: a command against an unreachable remote '
                        f'changed the real queue: {before} -> {after}')


def check_single_entry(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'one')
    code, rows, unparsed, err = run(script, 'enqueue', origin, NS, '10', sha,
                                    cwd=clones['a'])
    if not parsed(problems, label, 'a first enqueue', code, rows, unparsed):
        return
    if code != 0:
        problems.append(f'{label}: a first enqueue failed ({code}): {err.strip()}')
        return
    first = rows[0]
    if first.get('position') != 1 or first.get('depth') != 1 \
            or first.get('first') is not True:
        problems.append(f'{label}: a first enqueue reported {first}, expected '
                        f'position 1 of depth 1 and first true')
    epoch = first.get('epoch')
    time.sleep(1.1)
    code, rows, unparsed, _ = run(script, 'enqueue', origin, NS, '10', sha,
                                  cwd=clones['a'])
    if not parsed(problems, label, 'a repeated enqueue', code, rows, unparsed):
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
    code, rows, unparsed, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if not parsed(problems, label, 'queue after two enqueues', code, rows,
                  unparsed):
        return
    if len(rows) != 2:
        problems.append(f'{label}: queue reported {len(rows)} entries after '
                        f'two enqueues')
        return
    order = [row.get('pr') for row in rows]
    if order != [40, 20]:
        problems.append(f'{label}: queue order is {order}, expected [40, 20] - '
                        f'the earlier epoch must come first even though its '
                        f'change request number is higher, or the queue is '
                        f'ordering on the wrong key')
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '20',
                                  cwd=clones['b'])
    parsed(problems, label, 'a refused acquire', code, rows, unparsed)
    if code == 0:
        problems.append(f'{label}: PR 20 acquired the mutex while PR 40 was '
                        f'ahead of it in the queue')
    elif rows and rows[0].get('first') != 40:
        problems.append(f'{label}: a refused acquire reported first='
                        f'{rows[0].get("first")}, expected 40 so the waiting run '
                        f'knows what it is behind')
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '40',
                                  cwd=clones['a'])
    parsed(problems, label, 'the first entry acquiring', code, rows, unparsed)
    if code != 0:
        problems.append(f'{label}: the first entry in the queue could not '
                        f'acquire the mutex')


def check_equal_epoch(problems, label, script, base):
    origin, clones = plant(base)
    sha_a = commit(clones['a'], 'a')
    sha_b = commit(clones['b'], 'b')
    epoch = int(time.time())
    git('push', '-q', origin, f'{sha_a}:refs/claims/{NS}/q/{epoch}-70',
        cwd=clones['a'])
    git('push', '-q', origin, f'{sha_b}:refs/claims/{NS}/q/{epoch}-30',
        cwd=clones['b'])
    code, rows, unparsed, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if not parsed(problems, label, 'queue on an equal epoch', code, rows,
                  unparsed):
        return
    order = [row.get('pr') for row in rows]
    if order != [30, 70]:
        problems.append(
            f'{label}: on one epoch the queue order is {order}, expected '
            f'[30, 70] - an equal timestamp must break on the lower change '
            f'request number, and every other fixture here sleeps so this is '
            f'the only case that drives the secondary sort key')
    if any(r.get('epoch') != epoch for r in rows):
        problems.append(f'{label}: the planted epochs did not survive the '
                        f'read, so this case proved nothing: {rows}')


def check_no_entry(problems, label, script, base):
    origin, clones = plant(base)
    commit(clones['a'], 'a')
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '10',
                                  cwd=clones['a'])
    parsed(problems, label, 'acquire with no entry', code, rows, unparsed)
    if code == 0:
        problems.append(f'{label}: acquire succeeded for a change request that '
                        f'is not in the queue, breaking the invariant that a '
                        f'live holder always has its own entry')
    if holder_of(origin):
        problems.append(f'{label}: acquire created a holder ref for a change '
                        f'request with no queue entry')


def check_lease(problems, label, script, base):
    origin, clones = plant(base)
    held = commit(clones['a'], 'held')
    run(script, 'enqueue', origin, NS, '50', held, cwd=clones['a'])
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '50',
                                  cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: could not set up the lease case - acquire '
                        f'failed: {rows}')
        return
    entry = list(refs(origin, f'refs/claims/{NS}/q/*'))
    if len(entry) != 1:
        problems.append(f'{label}: expected one queue entry, found {entry}')
        return
    holding = holder_of(origin)
    git('push', origin, '--delete', entry[0], cwd=clones['a'])

    git('fetch', '-q', origin, f'refs/claims/{NS}/holder', cwd=clones['b'])
    git('checkout', '-q', '-B', 'probe', 'FETCH_HEAD', cwd=clones['b'])
    descendant = commit(clones['b'], 'descendant')
    if git('merge-base', '--is-ancestor', held, descendant,
           cwd=clones['b']).returncode != 0:
        problems.append(f'{label}: could not build a descendant sha, so the '
                        f'lease assertion below would not be testing the '
                        f'fast-forward case at all')
        return
    run(script, 'enqueue', origin, NS, '60', descendant, cwd=clones['b'])
    code, rows, unparsed, _ = run(script, 'queue', origin, NS, cwd=clones['b'])
    if not rows or rows[0].get('pr') != 60:
        problems.append(f'{label}: could not set up the lease case - PR 60 is '
                        f'not first in the queue, so a refusal below would be '
                        f'about the ordering rather than about the mutex')
        return
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '60',
                                  cwd=clones['b'])
    parsed(problems, label, 'a contending acquire', code, rows, unparsed)
    if code == 0:
        problems.append(
            f'{label}: PR 60 acquired the mutex while PR 50 still held it. its '
            f'head descends from the holder\'s, so a plain push takes the '
            f'ref by fast-forward - the mutex is not atomic and two runs can '
            f'merge at once. --force-with-lease with an empty expected value '
            f'is what refuses this')
    elif 'another run holds the mutex' not in str(rows):
        problems.append(f'{label}: PR 60 was refused while PR 50 held the mutex '
                        f'and the error does not say so: {rows}')
    if holder_of(origin) != holding:
        problems.append(f'{label}: the holder ref moved off the holding run\'s '
                        f'entry sha while it still held the mutex')


def blames_push(problems, label, case, code, rows, unparsed, want):
    if not parsed(problems, label, case, code, rows, unparsed):
        return
    if code == 0 or rows[0].get('acquired') is not False:
        problems.append(f'{label}: {case}: acquire reported exit {code} with '
                        f'{rows[0]} although its push failed')
    error = rows[0].get('error', '')
    if want not in error or 'another run holds' in error:
        problems.append(f'{label}: {case}: the error is {error!r}, expected '
                        f'{want!r} and no claim that another run holds the '
                        f'mutex. a run told that waits for a holder that does '
                        f'not exist')


def check_acquire_push_refused(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'])
    decoy = commit(clones['a'], 'decoy')
    git('push', '-q', origin,
        f'{decoy}:refs/heads/z/refs/claims/{NS}/holder', cwd=clones['a'])
    _, rows, _, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if len(rows) != 1 or rows[0].get('holding') is not False:
        problems.append(f'{label}: a branch whose name ends in the holder ref '
                        f'was read as the holder: {rows}')
    said = 'planted "refusal" a\\b'
    hook = os.path.join(origin, 'hooks', 'pre-receive')
    os.makedirs(os.path.dirname(hook), exist_ok=True)
    with open(hook, 'w', encoding='latin-1') as handle:
        handle.write(f"#!/bin/sh\nprintf '%s\\n' '{said} \xe9' >&2\nexit 1\n")
    os.chmod(hook, 0o755)
    try:
        code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '10',
                                      cwd=clones['a'])
    except UnicodeDecodeError as error:
        problems.append(f'{label}: a byte that is not UTF-8 in the remote\'s '
                        f'message reached the output: {error}')
        return
    if holder_of(origin):
        problems.append(f'{label}: the remote was made to refuse every push and '
                        f'a holder ref exists anyway, so this case proved nothing')
        return
    blames_push(problems, label, 'a refused push with no holder', code, rows,
                unparsed, said)


def check_acquire_push_fails_without_a_rival(problems, label, script, base):
    shim = os.path.join(base, 'shim')
    os.makedirs(shim)
    with open(os.path.join(shim, 'git'), 'w', encoding='utf-8') as handle:
        handle.write(PUSH_FAIL_SHIM)
    os.chmod(os.path.join(shim, 'git'), 0o755)
    for mode in ('offline', 'landed'):
        where = os.path.join(base, mode)
        os.makedirs(where)
        origin, clones = plant(where)
        sha = commit(clones['a'], mode)
        run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'])
        env = dict(os.environ, PATH=shim + os.pathsep + os.environ.get('PATH', ''),
                   REAL_GIT=shutil.which('git'), PUSH_MODE=mode)
        code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '10',
                                      cwd=clones['a'], env=env)
        blames_push(problems, label, f'a failed push, {mode}', code, rows,
                    unparsed, 'fatal: planted push failure')
        if holder_of(origin) != (entry_of(origin, 10) if mode == 'landed'
                                 else None):
            problems.append(f'{label}: the {mode} push left the holder ref at '
                            f'{holder_of(origin)}, so this case proved nothing')
            continue
        code, rows, _, _ = run(script, 'acquire', origin, NS, '10',
                               cwd=clones['a'])
        if code != 0:
            problems.append(f'{label}: a second acquire after the {mode} push '
                            f'exited {code}, so the retry the merge steps '
                            f'prescribe cannot work: {rows}')


def shimmed(base, shims, **extra):
    shim = os.path.join(base, 'shim')
    os.makedirs(shim, exist_ok=True)
    for name, text in shims.items():
        path = os.path.join(shim, name)
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
        os.chmod(path, 0o755)
    return dict(os.environ, PATH=shim + os.pathsep + os.environ.get('PATH', ''),
                REAL_GIT=shutil.which('git'), **extra)


def check_shared_head(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'shared')
    git('fetch', '-q', clones['a'], 'HEAD', cwd=clones['b'])
    early, late, now = (shimmed(base, {'date': DATE_SHIM}, FAKE_NOW=stamp)
                        for stamp in ('1000', '2000', '2010'))
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'], env=late)
    code, rows, _, _ = run(script, 'acquire', origin, NS, '10', cwd=clones['a'])
    run(script, 'enqueue', origin, NS, '20', sha, cwd=clones['b'], env=early)
    holding = holder_of(origin)
    _, rows, _, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if code != 0 or [r.get('pr') for r in rows] != [20, 10]:
        problems.append(f'{label}: could not set up the shared-head case - PR 10 '
                        f'must hold the mutex with PR 20 ahead of it: {rows}')
        return
    if [r.get('sha') for r in rows] != [sha, sha]:
        problems.append(f'{label}: queue does not report the head each entry was '
                        f'made from, expected {sha} twice: {rows}')
    if [r.get('pr') for r in rows if r.get('holding')] != [10]:
        problems.append(f'{label}: PR 10 holds the mutex and queue marks these '
                        f'as holding: {rows}. two entries on one commit must '
                        f'not read as one holder')
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '20',
                                  cwd=clones['b'])
    parsed(problems, label, 'acquire on a shared head', code, rows, unparsed)
    if code == 0:
        problems.append(f'{label}: PR 20 acquired the mutex while PR 10 held it. '
                        f'both were enqueued on one commit, so the push carried '
                        f'the value the ref already had and git answered '
                        f'everything up-to-date without reading the lease')
    elif 'another run holds the mutex' not in str(rows):
        problems.append(f'{label}: PR 20 was refused while PR 10 held the mutex '
                        f'and the error does not say so: {rows}')
    _, rows, _, _ = run(script, 'prune', origin, NS, '500', cwd=clones['b'],
                        env=now)
    if [(r.get('pr'), r.get('was_holder')) for r in rows] != [(20, False)] \
            or holder_of(origin) != holding:
        problems.append(f'{label}: pruning PR 20, which shares its commit with '
                        f'the holder, took the holder for it: {rows}')
    run(script, 'enqueue', origin, NS, '20', sha, cwd=clones['b'], env=early)
    code, rows, _, _ = run(script, 'release', origin, NS, '20', cwd=clones['b'])
    if code != 0 or not rows or rows[0].get('held_mutex') is not False \
            or holder_of(origin) != holding:
        problems.append(f'{label}: releasing PR 20, which shares its commit with '
                        f'the holder, dropped the mutex PR 10 holds: {rows}')


def check_stalled_enqueue(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    trigger = os.path.join(base, 'trigger')
    open(trigger, 'w', encoding='utf-8').close()
    stalled = shimmed(base, {'git': STALL_SHIM, 'date': DATE_SHIM},
                      STALL_TRIGGER=trigger, STALL_HEAD=sha, CLAIM=script,
                      CLAIM_NS=NS, REAL_PATH=os.environ.get('PATH', ''),
                      FAKE_NOW=str(int(time.time()) - 60))
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'], env=stalled)
    holding = holder_of(origin)
    if os.path.exists(trigger) or not holding \
            or len(refs(origin, f'refs/claims/{NS}/q/*')) != 1:
        problems.append(f'{label}: could not set up the stalled enqueue - the '
                        f'second run must hold the mutex and one entry must be '
                        f'left: {refs(origin, "refs/claims/*")}')
        return
    _, rows, _, _ = run(script, 'prune', origin, NS, TTL, cwd=clones['a'])
    if rows or holder_of(origin) != holding:
        problems.append(f'{label}: prune dropped a live holder. two runs enqueued '
                        f'PR 10 at one head, the slower one removed the other\'s '
                        f'entry as the duplicate, and the entry it left has '
                        f'another value than the holder: {rows}')


def check_acquire_from_another_clone(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'])
    pushed = os.path.join(base, 'pushed')
    code, rows, unparsed, _ = run(
        script, 'acquire', origin, NS, '10', cwd=clones['b'],
        env=shimmed(base, {'git': FETCH_FAIL_SHIM}, PUSHED=pushed))
    blames_push(problems, label, 'a failed fetch of the entry', code, rows,
                unparsed, 'fatal: planted fetch failure')
    if os.path.exists(pushed):
        problems.append(f'{label}: acquire pushed after it could not fetch the '
                        f'queue entry, so git can only answer bad object: {rows}')
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '10',
                                  cwd=clones['b'])
    parsed(problems, label, 'acquire from another clone', code, rows, unparsed)
    entry = entry_of(origin, 10)
    if code != 0 or not entry or holder_of(origin) != entry:
        problems.append(f'{label}: a clone that did not make the queue entry '
                        f'{entry} could not acquire with it and left the holder '
                        f'at {holder_of(origin)}, so a run resumed on another '
                        f'machine is stuck: {rows}')


def check_abandoned_holder_head(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    run(script, 'enqueue', origin, NS, '10', sha, cwd=clones['a'])
    run(script, 'acquire', origin, NS, '10', cwd=clones['a'])
    for ref in refs(origin, f'refs/claims/{NS}/q/*'):
        git('push', '-q', origin, '--delete', ref, cwd=clones['a'])
    _, rows, _, _ = run(script, 'queue', origin, NS, cwd=clones['b'])
    if [(r.get('abandoned'), r.get('sha')) for r in rows] != [(True, sha)]:
        problems.append(f'{label}: queue must list one abandoned holder with the '
                        f'head {sha} it was made from: {rows}')
    _, rows, _, _ = run(script, 'prune', origin, NS, TTL, cwd=clones['b'])
    if [(r.get('pruned'), r.get('sha')) for r in rows] != [(True, sha)] \
            or holder_of(origin):
        problems.append(f'{label}: prune must drop the abandoned holder and '
                        f'report the head {sha} it was made from: {rows}')


def check_moved_head(problems, label, script, base):
    origin, clones = plant(base)
    enqueued = commit(clones['a'], 'enqueued')
    run(script, 'enqueue', origin, NS, '70', enqueued, cwd=clones['a'])
    code, rows, unparsed, _ = run(script, 'acquire', origin, NS, '70',
                                  cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: acquire failed while setting up the '
                        f'moved-head case: {rows}')
        return
    entry = entry_of(origin, 70)
    if not entry or holder_of(origin) != entry:
        problems.append(
            f'{label}: the holder ref is {holder_of(origin)}, expected the '
            f'queue entry sha {entry}. keying the mutex on anything that '
            f'moves is the defect this case exists for')

    moved = commit(clones['a'], 'merged the base in')
    if moved == enqueued:
        problems.append(f'{label}: the head did not move, so this case proved '
                        f'nothing')
        return

    code, rows, unparsed, _ = run(script, 'queue', origin, NS, cwd=clones['a'])
    if not parsed(problems, label, 'queue after the head moved', code, rows,
                  unparsed):
        return
    mine = [r for r in rows if r.get('pr') == 70]
    if not mine or mine[0].get('holding') is not True:
        problems.append(
            f'{label}: after its head moved the real holder reads '
            f'holding={mine[0].get("holding") if mine else None}, expected '
            f'True. the merge sequence consults exactly this field before '
            f'merging, so a false reading stops the run that does hold it: '
            f'{rows}')

    code, rows, unparsed, _ = run(script, 'release', origin, NS, '70',
                                  cwd=clones['a'])
    if not parsed(problems, label, 'release after the head moved', code, rows,
                  unparsed):
        return
    if code != 0 or rows[0].get('released') is not True \
            or rows[0].get('held_mutex') is not True:
        problems.append(
            f'{label}: the legitimate holder could not release after its head '
            f'moved: exit {code}, {rows[0]}. this is the shipped critical '
            f'defect - the merge sequence moves the head between acquire and '
            f'release, so keying release on a caller-supplied head stranded '
            f'the mutex on every contended run')
    if holder_of(origin):
        problems.append(f'{label}: the holder ref survived a release by its '
                        f'own holder after the head moved, so every later '
                        f'merge waits on a mutex nobody holds')
    if refs(origin, f'refs/claims/{NS}/q/*'):
        problems.append(f'{label}: the queue entry survived its run\'s release')


def check_release_scope(problems, label, script, base):
    origin, clones = plant(base)
    sha_a = commit(clones['a'], 'a')
    sha_b = commit(clones['b'], 'b')
    run(script, 'enqueue', origin, NS, '70', sha_a, cwd=clones['a'])
    run(script, 'acquire', origin, NS, '70', cwd=clones['a'])
    run(script, 'enqueue', origin, NS, '80', sha_b, cwd=clones['b'])

    code, rows, unparsed, _ = run(script, 'release', origin, NS, '80',
                                  cwd=clones['b'])
    parsed(problems, label, "a non-holder's release", code, rows, unparsed)
    if code != 0:
        problems.append(f'{label}: a non-holder could not release its own '
                        f'queue entry (exit {code})')
    elif rows[0].get('held_mutex') is not False:
        problems.append(f'{label}: a non-holder\'s release reported held_mutex '
                        f'{rows[0].get("held_mutex")}; it must not claim to '
                        f'have dropped a mutex it never held')
    if not entry_of(origin, 70) or holder_of(origin) != entry_of(origin, 70):
        problems.append(f'{label}: a non-holder\'s release dropped the holder '
                        f'ref, so any run can free another run\'s mutex')

    code, rows, unparsed, _ = run(script, 'release', origin, NS, '70',
                                  cwd=clones['a'])
    parsed(problems, label, "the holder's release", code, rows, unparsed)
    if code != 0 or rows[0].get('held_mutex') is not True:
        problems.append(f'{label}: the holder\'s release did not report '
                        f'dropping the mutex: exit {code}, {rows}')
    if holder_of(origin):
        problems.append(f'{label}: the holder ref survived its holder\'s release')

    code, rows, unparsed, _ = run(script, 'release', origin, NS, '70',
                                  cwd=clones['a'])
    parsed(problems, label, 'a second release', code, rows, unparsed)
    if code != 0:
        problems.append(f'{label}: a second release exited {code}; releasing on '
                        f'the way out of a failure is prescribed, so it has to '
                        f'be safe when nothing is held')


def check_release_cannot_drop(problems, label, script, base):
    origin, clones = plant(base)
    enqueued = commit(clones['a'], 'enqueued')
    run(script, 'enqueue', origin, NS, '70', enqueued, cwd=clones['a'])
    code, rows, _, _ = run(script, 'acquire', origin, NS, '70', cwd=clones['a'])
    if code != 0:
        problems.append(f'{label}: acquire failed while setting up the '
                        f'refused-delete case: {rows}')
        return
    holding = holder_of(origin)
    hook = os.path.join(origin, 'hooks', 'pre-receive')
    os.makedirs(os.path.dirname(hook), exist_ok=True)
    with open(hook, 'w', encoding='utf-8') as handle:
        handle.write('#!/bin/sh\nexit 1\n')
    os.chmod(hook, 0o755)
    code, rows, unparsed, _ = run(script, 'release', origin, NS, '70',
                                  cwd=clones['a'])
    os.remove(hook)
    if not parsed(problems, label, 'a release the remote refuses', code, rows,
                  unparsed):
        return
    if holder_of(origin) != holding:
        problems.append(f'{label}: the remote was made to refuse every push '
                        f'and the holder ref went away anyway, so this case '
                        f'proved nothing')
        return
    if code == 0 or rows[0].get('released') is not False \
            or rows[0].get('held_mutex') is not True:
        problems.append(
            f'{label}: release could not drop a mutex this change request '
            f'holds and reported exit {code} with {rows[0]}. it has to exit '
            f'non-zero and say so: a stranded mutex reported as released is '
            f'what turns one failed push into every later merge waiting '
            f'forever, and nothing downstream re-reads the holder to notice')


def check_prune_ttl(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    fresh = commit(clones['a'], 'fresh')
    old = int(time.time()) - 20000
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/q/{old}-90',
        cwd=clones['a'])
    run(script, 'enqueue', origin, NS, '95', fresh, cwd=clones['a'])

    code, rows, unparsed, _ = run(script, 'prune', origin, NS, TTL,
                                  cwd=clones['a'])
    parsed(problems, label, 'prune', code, rows, unparsed)
    if code != 0:
        problems.append(f'{label}: prune exited {code}')
    pruned = [r.get('pr') for r in rows if r.get('pruned')]
    if 90 not in pruned:
        problems.append(f'{label}: prune left an entry past the ttl in place: '
                        f'{rows}')
    if 95 in pruned:
        problems.append(f'{label}: prune dropped a fresh queue entry')
    live = refs(origin, f'refs/claims/{NS}/q/*')
    if any(r.endswith('-90') for r in live):
        problems.append(f'{label}: the stale entry is still on the remote '
                        f'after prune reported it')
    if not any(r.endswith('-95') for r in live):
        problems.append(f'{label}: prune removed the fresh entry from the remote')


def check_prune_spares_live_holder(problems, label, script, base):
    origin, clones = plant(base)
    enqueued = commit(clones['a'], 'enqueued')
    run(script, 'enqueue', origin, NS, '70', enqueued, cwd=clones['a'])
    run(script, 'acquire', origin, NS, '70', cwd=clones['a'])
    holding = holder_of(origin)
    commit(clones['a'], 'merged the base in')

    code, rows, unparsed, _ = run(script, 'prune', origin, NS, TTL,
                                  cwd=clones['a'])
    parsed(problems, label, 'prune with a live holder', code, rows, unparsed,
           want_rows=False)
    if code != 0:
        problems.append(f'{label}: prune exited {code} with a live holder')
    if any(r.get('pruned') for r in rows):
        problems.append(
            f'{label}: prune dropped something belonging to a holder inside '
            f'the ttl whose head had moved: {rows}')
    if not holding or holder_of(origin) != holding:
        problems.append(
            f'{label}: prune freed a LIVE holder\'s mutex. it is inside the '
            f'ttl, and its head moving since enqueue is what the merge '
            f'sequence does on every contended run - two runs then merge at '
            f'once')
    if not refs(origin, f'refs/claims/{NS}/q/*'):
        problems.append(
            f'{label}: prune aged out the live holder\'s own queue entry, '
            f'which manufactures the abandoned-holder state whose deletion '
            f'has no age gate')


def check_prune_dead_holder(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    old = int(time.time()) - 20000
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/q/{old}-90',
        cwd=clones['a'])
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/holder', cwd=clones['a'])

    code, rows, unparsed, _ = run(script, 'prune', origin, NS, TTL,
                                  cwd=clones['a'])
    parsed(problems, label, 'prune on a dead holder', code, rows, unparsed)
    if code != 0:
        problems.append(f'{label}: prune exited {code} on a dead holder')
    held = [r for r in rows if r.get('was_holder')]
    if not held:
        problems.append(
            f'{label}: prune did not report dropping an aged-out holder. the '
            f'real killed-session state is the holder ref AND its own queue '
            f'entry, both past the ttl: {rows}')
    elif held[0].get('pruned') is not True:
        problems.append(f'{label}: prune found the dead holder and did not '
                        f'drop it: {held[0]}')
    if holder_of(origin):
        problems.append(f'{label}: the dead holder\'s ref survived prune, so a '
                        f'killed session wedges every later merge')
    if refs(origin, f'refs/claims/{NS}/q/*'):
        problems.append(f'{label}: the dead holder\'s queue entry survived prune')


def check_prune_abandoned_holder(problems, label, script, base):
    origin, clones = plant(base)
    sha = commit(clones['a'], 'a')
    git('push', '-q', origin, f'{sha}:refs/claims/{NS}/holder', cwd=clones['a'])
    code, rows, unparsed, _ = run(script, 'prune', origin, NS, TTL,
                                  cwd=clones['a'])
    parsed(problems, label, 'prune on an abandoned holder', code, rows,
           unparsed)
    if code != 0:
        problems.append(f'{label}: prune exited {code} on an abandoned holder')
    orphans = [r for r in rows if r.get('abandoned_holder')]
    if not orphans:
        problems.append(
            f'{label}: prune did not report a holder ref matching no queue '
            f'entry. that state is reachable only by a failure between '
            f'release\'s two pushes, and nothing else can clear it: {rows}')
    elif orphans[0].get('pruned') is not True:
        problems.append(f'{label}: prune reported an abandoned holder and did '
                        f'not drop it: {orphans[0]}')
    if holder_of(origin):
        problems.append(f'{label}: the abandoned holder ref survived prune, so '
                        f'a failure between release\'s two pushes wedges every '
                        f'later merge')


def check_prune_spares_racing_holder(problems, label, script, base):
    shim = os.path.join(base, 'shim')
    os.makedirs(shim)
    with open(os.path.join(shim, 'git'), 'w', encoding='utf-8') as handle:
        handle.write(RACE_SHIM)
    os.chmod(os.path.join(shim, 'git'), 0o755)
    for command in ('prune', 'queue'):
        where = os.path.join(base, command)
        os.makedirs(where)
        origin, clones = plant(where)
        sha = commit(clones['a'], command)
        trigger = os.path.join(where, 'trigger')
        open(trigger, 'w', encoding='utf-8').close()
        entry = f'refs/claims/{NS}/q/{int(time.time())}-70'
        env = dict(os.environ, PATH=shim + os.pathsep + os.environ.get('PATH', ''),
                   REAL_GIT=shutil.which('git'), RACE_TRIGGER=trigger,
                   RACE_SHA=sha, RACE_ENTRY=entry)
        args = (command, origin, NS) + ((TTL,) if command == 'prune' else ())
        code, rows, unparsed, _ = run(script, *args, cwd=clones['a'], env=env)
        parsed(problems, label, f'{command} racing an acquire', code, rows,
               unparsed, want_rows=command == 'queue')
        if os.path.exists(trigger):
            problems.append(f'{label}: {command} never read the holder through '
                            f'the shim, so the racing-holder case proved '
                            f'nothing')
            continue
        if code != 0:
            problems.append(f'{label}: {command} exited {code} while a run '
                            f'acquired between its two reads')
        if holder_of(origin) != sha or entry not in refs(
                origin, f'refs/claims/{NS}/q/*'):
            problems.append(
                f'{label}: {command} removed a live holder that enqueued and '
                f'acquired between the queue read and the holder read. its '
                f'entry is missing only from the stale snapshot, so deleting '
                f'the mutex lets two merge sequences interleave: {rows}')
        if command == 'prune' and any(r.get('abandoned_holder') for r in rows):
            problems.append(f'{label}: prune called a live, first-in-line '
                            f'holder abandoned: {rows}')
        if command == 'queue':
            mine = [r for r in rows if r.get('pr') == 70]
            if any(r.get('abandoned') for r in rows) or not mine \
                    or mine[0].get('holding') is not True:
                problems.append(
                    f'{label}: queue reported a live holder that acquired '
                    f'between its two reads as abandoned rather than listing '
                    f'it as holding, so the page and the pruner disagree: '
                    f'{rows}')


def check_reread_failure_fails_closed(problems, label, script, base):
    shim = os.path.join(base, 'shim')
    os.makedirs(shim)
    with open(os.path.join(shim, 'git'), 'w', encoding='utf-8') as handle:
        handle.write(REREAD_FAIL_SHIM)
    os.chmod(os.path.join(shim, 'git'), 0o755)
    for command in ('prune', 'queue'):
        where = os.path.join(base, command)
        os.makedirs(where)
        origin, clones = plant(where)
        aged = commit(clones['a'], 'aged')
        held = commit(clones['a'], 'held')
        entry = f'refs/claims/{NS}/q/{int(time.time()) - 20000}-90'
        git('push', '-q', origin, f'{aged}:{entry}', cwd=clones['a'])
        git('push', '-q', origin, f'{held}:refs/claims/{NS}/holder',
            cwd=clones['a'])
        fired = os.path.join(where, 'fired')
        env = dict(os.environ, PATH=shim + os.pathsep + os.environ.get('PATH', ''),
                   REAL_GIT=shutil.which('git'),
                   FAIL_SEEN=os.path.join(where, 'seen'), FAIL_FIRED=fired)
        args = (command, origin, NS) + ((TTL,) if command == 'prune' else ())
        code, rows, unparsed, _ = run(script, *args, cwd=clones['a'], env=env)
        parsed(problems, label, f'{command} with a failed re-read', code, rows,
               unparsed)
        if not os.path.exists(fired):
            problems.append(f'{label}: {command} never re-read the queue through '
                            f'the shim, so the failed re-read case proved '
                            f'nothing')
            continue
        if code == 0:
            problems.append(
                f'{label}: {command} exited 0 when the queue re-read after the '
                f'holder read failed, so it acted on the stale first snapshot - '
                f'the one that cannot see a holder who acquired between the '
                f'reads: {rows}')
        if 'could not read the queue' not in str(rows):
            problems.append(f'{label}: {command} did not say the queue could not '
                            f'be read when its re-read failed: {rows}')
        if any(r.get('abandoned_holder') or r.get('abandoned')
               or r.get('pruned') for r in rows):
            problems.append(f'{label}: {command} reported an abandoned holder or '
                            f'a prune off a failed re-read: {rows}')
        if holder_of(origin) != held or entry not in refs(
                origin, f'refs/claims/{NS}/q/*'):
            problems.append(f'{label}: {command} changed the remote after its '
                            f'queue re-read failed')


CASES = (
    check_arg_validation,
    check_unreadable_queue,
    check_single_entry,
    check_order,
    check_equal_epoch,
    check_no_entry,
    check_lease,
    check_acquire_push_refused,
    check_acquire_push_fails_without_a_rival,
    check_shared_head,
    check_stalled_enqueue,
    check_acquire_from_another_clone,
    check_abandoned_holder_head,
    check_moved_head,
    check_release_scope,
    check_release_cannot_drop,
    check_prune_ttl,
    check_prune_spares_live_holder,
    check_prune_dead_holder,
    check_prune_abandoned_holder,
    check_prune_spares_racing_holder,
    check_reread_failure_fails_closed,
)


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
        for case in CASES:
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
          f'{"y" if driven == 1 else "ies"}, {len(CASES)} cases each '
          f'({", ".join(profiles)})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
