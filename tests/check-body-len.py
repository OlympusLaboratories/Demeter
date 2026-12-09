#!/usr/bin/env python3
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PYTHON_ADAPTER = 'github-api.sh'
BASH_ADAPTER = 'gitlab-api.sh'

SENT = ("Here's a description with a ` backtick, an 'apostrophe',\n"
        'a newline, a "quote" and multi-byte text: café — ✓\n')

RULES = """every length a forge adapter emits is a fact about the text it sent

Each subcommand that writes prose to the forge emits a length beside the
identifiers. That length is the only signal a caller gets that the write landed
with the text it handed over, and it used to be read off the API's own response
-- a field no API is obliged to echo back. A correct write then reported 0,
which reads as "the description is empty". The four sites and their fields:

  github-api.sh  update-pr-description    body_len
  github-api.sh  create-pr                body_len
  gitlab-api.sh  update-note              body_len
  gitlab-api.sh  update-mr-description    description_len

What is asserted, per site, is one property: the emitted length equals the
length of the text the request actually carried, and the request carried the
text that was handed in. Both halves are needed. The length alone passes on a
subcommand that reports a correct count for prose it never sent; the payload
alone passes on one that sends the right prose and miscounts it.

Why three response shapes rather than one. The defect was intermittent: the
same subcommand reported the right length on one run and 0 on another, because
the response carried the field sometimes and not others. A fix verified only
against a response that omits the field would also pass on the old code reading
a response that includes it, and prove nothing. So every site is driven over:

  the response echoes the field        the old code passes here, the fix must too
  the response omits the field         the old code reports 0
  the response carries a DIFFERENT value   the sharp one -- no count sourced from
                                       the response can pass it, whatever the
                                       response happens to contain

The third shape is what makes this a check on where the number comes from
rather than on what one particular API returned on one particular day.

Why it drives the adapters rather than reading them. The property is an
equality between a number the code emits and a number the test computes, which
no pattern over the source establishes -- and the counting sits inside a python
snippet embedded in a shell string on one adapter, where a grep cannot tell a
count of the sent text from a count of the response.

  the python adapter  imported with SourceFileLoader, the technique
                      check-api-help-shape.py already uses on the same file.
                      api_post is stubbed to return each shape and to record
                      the payload it was handed; emit is captured.
  the shell adapter   run under bash with a stub curl earlier on PATH and HOME
                      pointed at a planted .claude/.mcp.json, the fallback the
                      script reads its token from before dispatching when
                      ~/.secrets has no GitLab line, as on rdev. The stub
                      records the body it was given -- resolving curl's own
                      @file form -- and prints the canned response. That drives
                      the shipped pipeline including the real embedded snippet,
                      so there is no anchor span here to drift.

The payload carries an apostrophe, a backtick, a double quote, a newline and
multi-byte text throughout. The first four are what break a snippet built by
interpolating the body into its own source, which is why the shell sites pass
the text as argv or read it back from the file. The last is what makes a byte
count differ from a character count, so a site that switched to counting bytes
is caught rather than passing by coincidence on ASCII.

update-mr-description is driven twice, through a real file and through "-" on
stdin. Those are different code paths: stdin can only be read once, so the
subcommand has to buffer it before the request can be built and counted, and a
fix that works for a named file can leave the stdin path broken or hanging.

create-pr is driven with no body file and with an empty one, which are also
different: the first must emit 0 and send no body key at all, the second must
emit 0 and send an empty one. That pins behaviour the main fix had to preserve
rather than a new guarantee -- a create-pr that started omitting an empty body
would be a silent change to what reaches the forge.

Why this test is owed. check-transform.py compares each file against its
counterpart across profiles, and both adapters are PRESENCE_EXEMPT: the python
one is compared against nothing at all, and the shell one's copies are compared
only to each other, so the same wrong count in every copy is drift to nobody.
check-api-help-shape.py re-derives each subcommand's output SHAPE and would not
notice a wrong number inside a correctly-shaped object.

Which profiles it covers. The roster comes from profile_discovery.discover("scripts"),
the one owner of which profiles are real. Each discovered profile is searched
for each adapter name, so a profile shipping its own scripts directory and
neither adapter is a named failure rather than a silent skip, no adapter at all
anywhere is a failure, and zero discovered profiles is a failure -- that being
the one state in which every assertion above would pass vacuously."""


STUB_CURL = """#!/bin/sh
: > "$BODY_LEN_ARGV"
rm -f "$BODY_LEN_SENT"
for arg in "$@"; do
  printf '%s\\n' "$arg" >> "$BODY_LEN_ARGV"
  case "$arg" in
    description@*) cat "${arg#description@}" > "$BODY_LEN_SENT" ;;
    body=*) printf '%s' "${arg#body=}" > "$BODY_LEN_SENT" ;;
  esac
done
cat "$BODY_LEN_RESPONSE"
"""


def shapes(field):
    return (
        ('the response echoes %s' % field, {field: SENT}),
        ('the response omits %s' % field, {}),
        ('the response carries a different %s' % field, {field: 'x'}),
    )


def load_module(path):
    loader = importlib.machinery.SourceFileLoader('adapter_body_len', path)
    spec = importlib.util.spec_from_loader('adapter_body_len', loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def drive_python(module, command, args, response):
    seen = {}
    captured = []

    def stub_post(token, path, payload, method='POST'):
        seen['path'] = path
        seen['payload'] = payload
        seen['method'] = method
        return dict(response)

    saved = module.api_post, module.emit
    module.api_post = stub_post
    module.emit = captured.append
    try:
        module.COMMANDS[command]('stub-token', args)
    finally:
        module.api_post, module.emit = saved
    return captured, seen


def expect_python(subcommand, label, field, emitted, seen, want_len, want_body):
    out = []
    if len(emitted) != 1:
        return ['%s, %s: emitted %d objects, expected exactly one'
                % (subcommand, label, len(emitted))]
    obj = emitted[0]
    if field not in obj:
        out.append('%s, %s: emits no %s' % (subcommand, label, field))
    elif obj[field] != want_len:
        out.append('%s, %s: reports %s %r, the request carried %d characters'
                   % (subcommand, label, field, obj[field], want_len))
    payload = seen.get('payload', {})
    if want_body is None:
        if 'body' in payload:
            out.append('%s, %s: no body file was given, yet the payload carries one'
                       % (subcommand, label))
    elif payload.get('body') != want_body:
        out.append('%s, %s: the payload did not carry the text that was read'
                   % (subcommand, label))
    return out


def check_python(path):
    module = load_module(path)
    failures = []
    with tempfile.TemporaryDirectory() as scratch:
        filled = os.path.join(scratch, 'body.md')
        with open(filled, 'w', encoding='utf-8') as handle:
            handle.write(SENT)
        empty = os.path.join(scratch, 'empty.md')
        open(empty, 'w').close()

        for label, extra in shapes('body'):
            base = {'number': 7, 'html_url': 'https://example.invalid/7', 'title': 'T'}
            response = dict(base, **extra)

            emitted, seen = drive_python(
                module, 'update-pr-description', ['o', 'r', '7', filled], response)
            failures += expect_python('update-pr-description', label, 'body_len',
                                      emitted, seen, len(SENT), SENT)
            if seen.get('method') != 'PATCH':
                failures.append('update-pr-description, %s: wrote with method %r, '
                                'not PATCH' % (label, seen.get('method')))

            emitted, seen = drive_python(
                module, 'create-pr', ['o', 'r', 'h', 'b', 'T', filled], response)
            failures += expect_python('create-pr with a body file', label, 'body_len',
                                      emitted, seen, len(SENT), SENT)

            emitted, seen = drive_python(
                module, 'create-pr', ['o', 'r', 'h', 'b', 'T', empty], response)
            failures += expect_python('create-pr with an empty body file', label,
                                      'body_len', emitted, seen, 0, '')

            emitted, seen = drive_python(
                module, 'create-pr', ['o', 'r', 'h', 'b', 'T'], response)
            failures += expect_python('create-pr with no body file', label, 'body_len',
                                      emitted, seen, 0, None)
    return failures


def drive_bash(path, argv, response, stdin_text=None):
    with tempfile.TemporaryDirectory() as scratch:
        home = os.path.join(scratch, 'home')
        os.makedirs(os.path.join(home, '.claude'))
        with open(os.path.join(home, '.claude', '.mcp.json'), 'w') as handle:
            json.dump({'mcpServers': {'gitlab': {
                'env': {'GITLAB_PERSONAL_ACCESS_TOKEN': 'stub-token'}}}}, handle)

        binned = os.path.join(scratch, 'bin')
        os.makedirs(binned)
        stub = os.path.join(binned, 'curl')
        with open(stub, 'w') as handle:
            handle.write(STUB_CURL)
        os.chmod(stub, 0o755)

        canned = os.path.join(scratch, 'response.json')
        with open(canned, 'w', encoding='utf-8') as handle:
            json.dump(response, handle)
        sent_log = os.path.join(scratch, 'sent')

        environment = dict(os.environ)
        environment.update({
            'HOME': home,
            'PATH': binned + os.pathsep + environment.get('PATH', ''),
            'BODY_LEN_ARGV': os.path.join(scratch, 'argv'),
            'BODY_LEN_SENT': sent_log,
            'BODY_LEN_RESPONSE': canned,
        })

        done = subprocess.run(['bash', path] + argv, env=environment,
                              input=stdin_text, capture_output=True, text=True,
                              timeout=60)
        sent = None
        if os.path.exists(sent_log):
            with open(sent_log, encoding='utf-8') as handle:
                sent = handle.read()
        return done, sent


def expect_bash(subcommand, label, field, done, sent, want_len):
    if done.returncode != 0:
        return ['%s, %s: exited %d: %s' % (subcommand, label, done.returncode,
                                           done.stderr.strip()[:160])]
    try:
        obj = json.loads(done.stdout)
    except ValueError:
        return ['%s, %s: stdout is not one JSON object: %r'
                % (subcommand, label, done.stdout[:160])]
    out = []
    if field not in obj:
        out.append('%s, %s: emits no %s' % (subcommand, label, field))
    elif obj[field] != want_len:
        out.append('%s, %s: reports %s %r, the request carried %d characters'
                   % (subcommand, label, field, obj[field], want_len))
    if sent is None:
        out.append('%s, %s: the request carried no body at all' % (subcommand, label))
    elif sent != SENT:
        out.append('%s, %s: the request carried %d characters, not the %d handed in'
                   % (subcommand, label, len(sent), want_len))
    return out


def check_bash(path):
    failures = []
    with tempfile.TemporaryDirectory() as scratch:
        described = os.path.join(scratch, 'description.md')
        with open(described, 'w', encoding='utf-8') as handle:
            handle.write(SENT)

        for label, extra in shapes('body'):
            response = dict({'id': 11, 'updated_at': '2026-01-01T00:00:00Z'}, **extra)
            done, sent = drive_bash(
                path, ['update-note', 'g%2Fp', '4', '11', SENT], response)
            failures += expect_bash('update-note', label, 'body_len',
                                    done, sent, len(SENT))

        for label, extra in shapes('description'):
            base = {'iid': 4, 'web_url': 'https://example.invalid/4', 'title': 'T'}
            response = dict(base, **extra)

            done, sent = drive_bash(
                path, ['update-mr-description', 'g%2Fp', '4', described], response)
            failures += expect_bash('update-mr-description from a file', label,
                                    'description_len', done, sent, len(SENT))

            done, sent = drive_bash(
                path, ['update-mr-description', 'g%2Fp', '4', '-'], response,
                stdin_text=SENT)
            failures += expect_bash('update-mr-description from stdin', label,
                                    'description_len', done, sent, len(SENT))
    return failures


RUNNERS = ((PYTHON_ADAPTER, check_python), (BASH_ADAPTER, check_bash))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('scripts')
    if not found:
        print(vacuous('scripts'))
        return 1

    adapters = []
    barren = []
    for profile in found:
        here = [
            (path, runner) for name, runner in RUNNERS
            for path in [os.path.join(REPO, 'profiles', profile,
                                      '.claude', 'scripts', name)]
            if os.path.isfile(path)
        ]
        if here:
            adapters.extend(here)
        else:
            barren.append(profile)

    if not adapters:
        print('no forge adapters found')
        return 1

    print('forge adapter emitted length is a fact about the text sent')
    print()
    broken = len(barren)
    for profile in barren:
        print('  fail — %s: ships its own .claude/scripts but neither %s nor %s'
              % (profile, PYTHON_ADAPTER, BASH_ADAPTER))
    for path, runner in adapters:
        relative = os.path.relpath(path, REPO)
        failures = runner(path)
        if failures:
            broken += 1
            print('  fail — %s' % relative)
            for line in failures:
                print('      %s' % line)
        else:
            print('  ok   — %s' % relative)
    print()
    if broken:
        print('failed')
        return 1
    print('passed (%d adapter copies across %d discovered profile(s): %s)'
          % (len(adapters), len(found), ', '.join(found)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
