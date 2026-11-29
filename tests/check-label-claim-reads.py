#!/usr/bin/env python3
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import urllib.error
from contextlib import redirect_stdout

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

ADAPTER = 'scripts/github-api.sh'

RULES = """
tests/check-label-claim-reads.py

  autopilot Step 9 serializes merges behind a forge label, and the label is the
  only thing standing between two runs merging onto bases neither pipeline
  evaluated. the adapter's label subcommands are what that sequence reads and
  writes, and NOTHING asserted their behaviour: check-api-help-shape.py pins
  each subcommand's output SHAPE and never its fields, check-verdict-commands.py
  pins that the subcommand exists and takes arguments, and
  check-serialized-merge-rule.py pins the prose that calls them. so the
  read-after-write verification in pr-label-add could be reverted and all 33
  checkers stayed green - measured, by reverting it.

  this checker drives the shipped functions with the transport stubbed. it
  imports each discovered profile's adapter by path and replaces api_get_all,
  api_post and api_delete, so nothing here reaches the network and nothing
  reimplements the logic - a test that copies the logic cannot catch the logic
  being deleted, which is check-profile-discovery.py's rule one directory over.

what it asserts, per discovered profile that ships the adapter

  pr-label-add reports applied only from the READ-BACK, never from the write
  returning. the POST is stubbed to succeed and the per-issue labels read is
  stubbed to answer empty: applied must be false and the exit non-zero. this is
  the assertion whose absence let the whole verification be reverted silently.

  pr-label-add emits claimed_at, and emits the stamp the events read
  establishes. that key is the one input the tie-break reads about its OWN
  claim, and before this change the only way to learn it was the filtered
  listing that lags - so a missing key sends the caller back to the lagging
  index with nothing reporting it.

  a read-back that FAILS after the write landed releases the label again. the
  POST succeeds, the labels read raises, and the assertion is that a DELETE was
  issued for that label and that applied is false - because the dangerous
  direction is a label applied with the caller told it holds nothing: step 1's
  prose says a run's own holding is answered by this write, so such a run never
  releases, and the three-hour TTL then forbids a sibling from clearing it. the
  release is asserted by the recorded DELETE rather than by the message.

  every failure path carries an applied key. a bare {"error": ...} is
  indistinguishable from a write that never landed, and the pre-change
  contract was that a non-zero exit meant the label was not applied.

  _claimed_at answers '' once the label has been removed. the events feed keeps
  the labeled event for ever, so taking the last one alone reports a claim that
  was released as still held; the assertion drives a labeled/unlabeled pair and
  a labeled/unlabeled/labeled triple, so a fix that merely ignored unlabeled
  events cannot pass.

  prs-with-label DROPS a hit the change request does not confirm. the filtered
  index is stubbed to return a change request and the per-issue read to deny
  the label, and the assertion is that nothing is emitted - which is the stale
  positive the index was measured producing for 1.9 to 3.0 seconds after a
  release.

  pr-label-check reports present false WITHOUT a stamp, so a caller cannot read
  a timestamp off a claim that is not held.

what it deliberately does not check

  the network. every call is stubbed; the forge's own consistency was measured
  by hand when this behaviour was designed and is recorded in skills/AGENTS.md.
  a checker that reached the forge would be a checker that fails offline.

  the gitlab adapter, which ships no label subcommands at all - the work
  profiles set merge_claim_label empty, so the claim sequence never runs there.
  a profile whose adapter carries no label subcommands is skipped by name in
  the ok line rather than silently.

  zero discovered profiles is an error, that being the state in which every
  assertion above would pass vacuously.
"""


class _Stub:
    def __init__(self):
        self.labels = []
        self.events = []
        self.listing = []
        self.raise_on = set()
        self.posts = []
        self.deletes = []

    def api_get_all(self, token, path, params=None, key=None):
        for marker in self.raise_on:
            if marker in path:
                raise urllib.error.HTTPError(path, 502, 'Bad gateway', {}, None)
        if path.endswith('/labels'):
            return list(self.labels)
        if path.endswith('/events'):
            return list(self.events)
        return list(self.listing)

    def api_post(self, token, path, payload, method='POST'):
        self.posts.append((path, payload))
        return {}

    def api_delete(self, token, path):
        self.deletes.append(path)
        return {}


def load(path):
    loader = importlib.machinery.SourceFileLoader('adapter_under_test', path)
    spec = importlib.util.spec_from_loader('adapter_under_test', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def bind(mod, stub):
    mod.api_get_all = stub.api_get_all
    mod.api_post = stub.api_post
    mod.api_delete = stub.api_delete
    return stub


def drive(mod, stub, command, args):
    bind(mod, stub)
    buf = io.StringIO()
    code = 0
    try:
        with redirect_stdout(buf):
            mod.COMMANDS[command]('token', args)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    rows = [json.loads(l) for l in buf.getvalue().split('\n') if l.strip()]
    return rows, code


def labeled(stamp, name='merging'):
    return {'event': 'labeled', 'label': {'name': name}, 'created_at': stamp}


def unlabeled(stamp, name='merging'):
    return {'event': 'unlabeled', 'label': {'name': name}, 'created_at': stamp}


def check(problems, profile, path):
    label = f'{profile}/{ADAPTER}'
    mod = load(path)
    if 'pr-label-add' not in mod.COMMANDS:
        return 0, True

    args = ['own', 'repo', '7', 'merging']

    stub = _Stub()
    stub.labels = []
    rows, code = drive(mod, stub, 'pr-label-add', args)
    if not rows or rows[-1].get('applied') is not False or code == 0:
        problems.append(
            f'{label}: pr-label-add reported applied={rows[-1].get("applied") if rows else None!r} '
            f'exit={code} when the read-back answered that the change request does not '
            f'carry the label. applied must come from the read-back, never from the '
            f'write returning, or the whole verification can be reverted unnoticed')
    if not stub.posts:
        problems.append(f'{label}: pr-label-add issued no label write at all, so this '
                        f'assertion is not driving the code it names')

    stub = _Stub()
    stub.labels = [{'name': 'merging'}]
    stub.events = [labeled('2026-11-29T06:56:10Z')]
    rows, code = drive(mod, stub, 'pr-label-add', args)
    last = rows[-1] if rows else {}
    if code != 0 or last.get('applied') is not True:
        problems.append(f'{label}: pr-label-add did not report a verified write as '
                        f'applied: {last!r} exit={code}')
    if 'claimed_at' not in last:
        problems.append(
            f'{label}: pr-label-add emits no claimed_at key. that stamp is the one '
            f'input the merge tie-break reads about its OWN claim, and without it the '
            f'caller is sent back to the filtered listing that lags: {last!r}')
    elif last.get('claimed_at') != '2026-11-29T06:56:10Z':
        problems.append(f'{label}: pr-label-add reported claimed_at '
                        f'{last.get("claimed_at")!r} rather than the stamp the events '
                        f'read establishes')

    stub = _Stub()
    stub.labels = [{'name': 'merging'}]
    stub.raise_on = {'/labels'}
    rows, code = drive(mod, stub, 'pr-label-add', args)
    last = rows[-1] if rows else {}
    if code == 0 or last.get('applied') is not False:
        problems.append(f'{label}: pr-label-add reported applied='
                        f'{last.get("applied")!r} exit={code} when the read-back '
                        f'raised after the write had landed')
    if not any('merging' in d for d in stub.deletes):
        problems.append(
            f'{label}: pr-label-add did not release the label after its read-back '
            f'failed, so a transient error leaves the repository-wide merge claim held '
            f'by a run that has been told it holds nothing. deletes={stub.deletes!r}')

    stub = _Stub()
    stub.raise_on = {'/issues/7/labels'}
    rows, code = drive(mod, stub, 'pr-label-add', args)
    for row in rows:
        if 'error' in row and 'applied' not in row:
            problems.append(
                f'{label}: pr-label-add emitted a bare error with no applied key: '
                f'{row!r}. a non-zero exit used to mean the label was not applied, so '
                f'a caller cannot tell a failed write from a failed read-back')

    stub = bind(mod, _Stub())
    stub.labels = [{'name': 'merging'}]
    stub.events = [labeled('2026-11-29T06:00:00Z'), unlabeled('2026-11-29T06:30:00Z')]
    if mod._claimed_at('token', 'own', 'repo', '7', 'merging') != '':
        problems.append(
            f'{label}: _claimed_at reported a stamp for a label whose last event is '
            f'unlabeled. the events feed keeps the labeled event for ever, so taking '
            f'the last labeled event alone reports a released claim as still held')
    stub.events = [labeled('2026-11-29T06:00:00Z'), unlabeled('2026-11-29T06:30:00Z'),
                   labeled('2026-11-29T07:00:00Z')]
    if mod._claimed_at('token', 'own', 'repo', '7', 'merging') != '2026-11-29T07:00:00Z':
        problems.append(
            f'{label}: _claimed_at lost the re-applied stamp after an unlabeled event, '
            f'so a claim taken, released and taken again reports no timestamp')

    stub = _Stub()
    stub.listing = [{'number': 7, 'title': 't', 'html_url': 'u', 'pull_request': {}}]
    stub.labels = []
    rows, _ = drive(mod, stub, 'prs-with-label', ['own', 'repo', 'merging'])
    if rows:
        problems.append(
            f'{label}: prs-with-label emitted a hit the change request does not '
            f'confirm: {rows!r}. the filtered index was measured reporting a released '
            f'label for up to 3 seconds, so an unconfirmed hit makes a run wait on a '
            f'claim nobody holds')

    if 'pr-label-check' in mod.COMMANDS:
        stub = _Stub()
        stub.labels = []
        rows, _ = drive(mod, stub, 'pr-label-check', args)
        last = rows[-1] if rows else {}
        if last.get('present') is not False or last.get('claimed_at') != '':
            problems.append(f'{label}: pr-label-check reported {last!r} for a change '
                            f'request that does not carry the label; present must be '
                            f'false and no stamp offered')
        stub = _Stub()
        stub.labels = [{'name': 'merging'}]
        stub.events = [labeled('2026-11-29T06:56:11Z')]
        rows, _ = drive(mod, stub, 'pr-label-check', args)
        last = rows[-1] if rows else {}
        if last.get('present') is not True or last.get('claimed_at') != '2026-11-29T06:56:11Z':
            problems.append(f'{label}: pr-label-check reported {last!r} for a change '
                            f'request that does carry the label')
    return 1, False


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES.strip())
        return 0

    profiles = discover('scripts')
    if not profiles:
        print(vacuous('scripts'), file=sys.stderr)
        return 1

    problems = []
    checked = 0
    skipped = []
    for profile in profiles:
        path = os.path.join(REPO, 'profiles', profile, '.claude', ADAPTER)
        if not os.path.isfile(path):
            skipped.append(f'{profile} (no {ADAPTER})')
            continue
        count, no_labels = check(problems, profile, path)
        if no_labels:
            skipped.append(f'{profile} (adapter ships no label subcommands)')
        checked += count

    if not checked:
        print(f'no adapter with label subcommands among {len(profiles)} discovered '
              f'profile(s): {", ".join(profiles)} — every assertion would pass '
              f'vacuously', file=sys.stderr)
        return 1

    if problems:
        for problem in problems:
            print(f'  FAIL {problem}', file=sys.stderr)
        print(f'\n{len(problems)} problem(s)', file=sys.stderr)
        return 1

    note = f'; skipped {", ".join(skipped)}' if skipped else ''
    print(f'ok: {checked} adapter copy(ies) driven across '
          f'{len(profiles)} discovered profile(s): {", ".join(profiles)}{note}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
