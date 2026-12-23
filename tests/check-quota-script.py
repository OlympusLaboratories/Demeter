#!/usr/bin/env python3
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import threading
import time
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO, discover, vacuous

RULES = """tests/check-quota-script.py

  drives .claude/scripts/quota.py, the one pause check for Claude and Codex, on
  planted HOME folders. a local server stands in for Claude, a stub for codex,
  and a stub for the macOS keychain, so no real login and no quota is used.

  copies       every profile that owns .claude/scripts ships the same
               executable quota.py
  decision     a session or weekly window at 90% or more pauses, whichever
               provider it is on. the return time is the latest reset of those
               windows, and "none" when one is weekly. a model limit and credits
               never gate. with no window meter it says so
  source       a fresh file of the VS Code extension is used with no request. an
               old one, a passed reset, no file, or --new asks the provider
  frequency    five runs at once make one request, and a second run within two
               minutes makes none. a wait time in either file is honoured: the old
               numbers are shown with their age, and nothing is asked. errors
               double the wait
  codex        found in the mise shims folder when PATH does not list it. no
               login, an API key, a missing codex and a hung one each give their
               reason. a hung one is cut off with every process it started: the
               npm launcher can run the real program as a child, and that child
               kept the output open and the lock held
  answers      a cut-off body, a line that is not HTTP, an impossible date and
               text that is not UTF-8 each still end in a decision line, and the
               other provider is still read
  login        a refused login is asked about once in two minutes on either
               provider, however many runs read it, and --new asks with a new
               login at once
  secrets      the token is in no output and in no file it writes, and the
               folders of the extensions are left as they were. a line break at
               its end is removed. one inside it makes Python repeat the whole
               token in the error, and Codex can repeat its own in a message
  wait         ends with RESET after the time, and with WAIT STOPPED on a signal.
               it refuses a bad time and one more than a day away
"""
TOKEN = 'planted-token-value'
CODEX_TOKEN = 'planted.codex-token_value.0123456789'
DRIVER = """
import importlib.util, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('quota', sys.argv[1])
quota = importlib.util.module_from_spec(spec)
spec.loader.exec_module(quota)
quota.CLAUDE_URL = sys.argv[2]
quota.ANSWER_SECONDS = 3
sys.exit(quota.main(sys.argv[3:]))
"""
STUB_CODEX = f"#!{sys.executable}\n" + """import json, os, subprocess, sys
open(os.environ['CODEX_ASKED'], 'a').write('asked\\n')
answer = json.load(open(os.environ['CODEX_ANSWER']))
if answer == 'hang':
    subprocess.Popen(['/bin/sleep', '20']).wait()
if answer == 'not text':
    sys.stdout.buffer.write(b'\\xff\\n')
    sys.exit()
for line in sys.stdin:
    request = json.loads(line)
    if request.get('id') == 2:
        print(json.dumps({'method': 'note', 'params': {}}))
        print(json.dumps({'id': 2, **answer}), flush=True)
"""


class Claude(BaseHTTPRequestHandler):
    status, headers_out, body, asked, delay = 200, {}, {}, [], 0

    def do_GET(self):
        Claude.asked.append(self.headers.get('Authorization'))
        time.sleep(Claude.delay)
        if isinstance(Claude.body, bytes):
            self.wfile.write(Claude.body)
            return
        self.send_response(Claude.status)
        for name, value in Claude.headers_out.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(json.dumps(Claude.body).encode())

    def log_message(self, *_):
        pass


def at(seconds):
    return int(time.time() + seconds)


def iso(seconds):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(seconds))


def claude_body(**percents):
    kinds = {'session': 'session', 'weekly': 'weekly_all', 'scoped': 'weekly_scoped'}
    return {'limits': [{'kind': kinds[name], 'percent': percent, 'resets_at': iso(at(3600)).replace('Z', '.123456+00:00'),
                        'scope': {'model': {'display_name': 'Fable'}}} for name, percent in percents.items()]}


def codex_answer(session, weekly, resets=3600, **others):
    limit = {'primary': {'usedPercent': session, 'windowDurationMins': 300, 'resetsAt': at(resets)},
             'secondary': {'usedPercent': weekly, 'windowDurationMins': 10080, 'resetsAt': at(400000)}}
    models = {name: {**limit, 'limitName': name, 'primary': {**limit['primary'], 'usedPercent': percent}} for name, percent in others.items()}
    return {'result': {'rateLimits': limit, 'rateLimitsByLimitId': {'codex': limit, **models}}}


class Machine:
    def __init__(self, script, url):
        self.script, self.url = script, url
        self.scratch = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.scratch.name, 'home')
        self.shims = os.path.join(self.home, '.local', 'share', 'mise', 'shims')
        bin_dir = os.path.join(self.scratch.name, 'bin')
        for folder in (bin_dir, self.shims, os.path.join(self.home, '.claude')):
            os.makedirs(folder)
        self.executable(os.path.join(bin_dir, 'security'), '#!/bin/sh\nexit 44\n')
        self.executable(os.path.join(self.shims, 'codex'), STUB_CODEX)
        self.path('.claude', '.credentials.json', {'claudeAiOauth': {'accessToken': TOKEN, 'expiresAt': at(9000) * 1000}})
        self.asked_codex = os.path.join(self.scratch.name, 'asked')
        self.answer_file = os.path.join(self.scratch.name, 'answer')
        self.codex(codex_answer(1, 1))
        self.env = {'HOME': self.home, 'PATH': f'{bin_dir}:/usr/bin:/bin',
                    'CODEX_ASKED': self.asked_codex, 'CODEX_ANSWER': self.answer_file,
                    'CLAUDE_USAGE_CACHE_DIR': os.path.join(self.home, 'cache-claude'),
                    'CODEX_USAGE_CACHE_DIR': os.path.join(self.home, 'cache-codex')}
        Claude.status, Claude.headers_out, Claude.body, Claude.asked, Claude.delay = 200, {}, claude_body(weekly=1), [], 0

    def executable(self, path, text):
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
        os.chmod(path, 0o755)

    def path(self, *parts):
        *parts, body = parts
        target = os.path.join(self.home, *parts)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, 'w', encoding='utf-8') as handle:
            json.dump(body, handle)
        return target

    def codex(self, answer):
        with open(self.answer_file, 'w', encoding='utf-8') as handle:
            json.dump(answer, handle)

    def extension(self, provider, meters, age=5, **extra):
        fetched = at(-age) * 1000
        return self.path(f'cache-{provider}', 'usage.json', {
            'updatedAt': fetched, 'intervalMs': 60000, **extra,
            'snapshot': {'fetchedAt': fetched, 'meters': [
                {'id': 'x', 'group': group, 'label': group, 'percent': percent, 'resetsAt': resets and resets * 1000}
                for group, percent, resets in meters]}})

    def own(self, provider):
        with open(os.path.join(self.home, '.claude', 'quota', f'{provider}.json'), encoding='utf-8') as handle:
            return json.load(handle)

    def forget(self, provider):
        path = os.path.join(self.home, '.claude', 'quota', f'{provider}.json')
        if os.path.exists(path):
            os.remove(path)

    def start(self, *args):
        return subprocess.Popen([sys.executable, '-c', DRIVER, self.script, self.url, *args], env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def run(self, *args):
        child = self.start(*args)
        out, err = child.communicate(timeout=60)
        saved = [path.read_text('utf-8') for path in pathlib.Path(self.home, '.claude', 'quota').glob('*')]
        for token in (TOKEN, CODEX_TOKEN, *self.env.get('CLAUDE_CODE_OAUTH_TOKEN', '').split()):
            if token in ''.join([out, err, *saved]):
                raise AssertionError('a token was printed or saved')
        return child.returncode, out, err

    def read(self, providers, *more):
        code, out, err = self.run('read', providers, *more)
        if code or err:
            raise AssertionError(f'read {providers} exited {code}: {err}')
        return out.splitlines()

    def codex_count(self):
        try:
            with open(self.asked_codex, encoding='utf-8') as handle:
                return len(handle.readlines())
        except OSError:
            return 0


def expect(actual, wanted, what):
    if actual != wanted:
        raise AssertionError(f'{what}: expected {wanted!r}, got {actual!r}')


def pauses_on_either_provider(m):
    m.extension('claude', [('session', 40, at(3600)), ('weekly', 89.9, at(90000))])
    expect(m.read('claude')[-1], 'carry on: the tightest window is claude weekly 89.9%', 'below the floor')
    first, last = at(7200), at(9000)
    m.extension('codex', [('session', 90, first)])
    expect(m.read('claude,codex')[-2:], ['pause: codex session 90%', f'return {iso(first)}'], 'codex at the floor')
    m.extension('claude', [('session', 95, last)])
    expect(m.read('claude,codex')[-2:], ['pause: claude session 95%', f'return {iso(last)}'], 'the last reset of both')
    m.extension('claude', [('session', 95, None)])
    expect(m.read('claude,codex')[-1], 'return none', 'a session window with no reset time')
    m.extension('claude', [('session', 95, last), ('weekly', 90, at(90000))])
    expect(m.read('claude,codex')[-1], 'return none', 'a weekly window at the floor')
    expect((Claude.asked, m.codex_count()), ([], 0), 'requests with fresh extension files')


def other_meters_never_gate(m):
    m.extension('claude', [('weekly', 10, at(90000)), ('scoped', 100, at(90000)), ('spend', 100, at(90000))])
    expect(m.read('claude')[-1], 'carry on: the tightest window is claude weekly 10%', 'a spent model limit')
    m.extension('claude', [('scoped', 100, at(90000))])
    expect(m.read('claude')[-1], 'no window meter', 'only a model limit')
    m.codex(codex_answer(12, 20, spark=100))
    lines = m.read('codex')
    expect([line.split('%')[0] for line in lines if '(not a gate)' in line],
           ['codex scoped: spark 5h 100', 'codex scoped: spark 7d 20'], 'the limit of one Codex model')
    expect(lines[-1], 'carry on: the tightest window is codex weekly 20%', 'a spent Codex model limit')


def asks_when_the_extension_has_nothing_current(m):
    Claude.body = claude_body(session=91, weekly=20, scoped=3)
    m.codex(codex_answer(12, 95))
    lines = m.read('claude,codex')
    expect(lines[-2:], ['pause: codex weekly 95%', 'return none'], 'direct readings')
    expect([line.split(':')[0] for line in lines[:-2]],
           ['claude session', 'claude weekly', 'claude scoped', 'codex session', 'codex weekly'], 'the meters')
    expect((Claude.asked, m.codex_count()), ([f'Bearer {TOKEN}'], 1), 'one request each')
    m.read('claude,codex')
    expect((len(Claude.asked), m.codex_count()), (1, 1), 'a second run within two minutes')
    m.extension('claude', [('session', 5, at(3600))])
    expect(m.read('claude')[-1], 'carry on: the tightest window is claude session 5%', 'a newer extension file')


def an_old_file_or_a_passed_reset_is_not_used(m):
    m.extension('claude', [('weekly', 99, at(90000))], age=61)
    expect(m.read('claude')[-1], 'carry on: the tightest window is claude weekly 1%', 'an old file')
    m.extension('codex', [('session', 99, at(-1))], age=5)
    expect(m.read('codex')[-1], 'carry on: the tightest window is codex session 1%', 'a passed reset')
    m.extension('claude', [('weekly', 50, at(90000))], age=20)
    expect(len(Claude.asked), 1, 'requests before --new')
    own = m.own('claude')
    own['snapshot']['fetchedAt'] -= 20000
    m.path('.claude', 'quota', 'claude.json', own)
    Claude.body = claude_body(weekly=97)
    expect(m.read('claude', '--new')[-2:], ['pause: claude weekly 97%', 'return none'], '--new')


def reads_the_older_claude_fields(m):
    resets = at(3600)
    Claude.body = {'five_hour': {'utilization': 91, 'resets_at': iso(resets)}, 'seven_day': {'utilization': 20, 'resets_at': None}}
    lines = m.read('claude')
    expect(lines[-2:], ['pause: claude session 91%', f'return {iso(resets)}'], 'the older fields')
    expect(lines[1], 'claude weekly: Weekly 20% used', 'the older weekly field')


def numbers_from_before_a_reset_are_never_a_fallback(m):
    m.extension('claude', [('session', 99, at(-1))], age=5)
    Claude.status = 500
    expect(m.read('claude'), ['claude: no reading: Claude answered HTTP 500', 'no window meter'], 'an error after a reset')


def runs_at_once_make_one_request(m):
    Claude.delay = 0.5
    children = [m.start('read', 'claude') for _ in range(5)]
    for child in children:
        child.communicate(timeout=60)
    expect(len(Claude.asked), 1, 'requests of five runs at once')


def waits_when_told_to(m):
    m.extension('claude', [('weekly', 93, at(90000))], age=600, retryUntil=at(500) * 1000, notice='Rate limited; backing off.')
    lines = m.read('claude')
    expect(lines[0], 'claude: these numbers are 10 minutes old, because there is no new reading: Rate limited; backing off.',
           'the wait of the extension')
    expect(lines[-2], 'pause: claude weekly 93%', 'the old numbers')
    expect(Claude.asked, [], 'requests during the wait')
    m.extension('claude', [('weekly', 93, at(90000))], age=600, retryUntil=at(500) * 1000, notice='Sign in', signIn=True)
    expect(m.read('claude')[-1], 'carry on: the tightest window is claude weekly 1%', 'the wait of a signed-out extension')


def keeps_the_wait_of_the_server(m):
    for asked, wait in enumerate(('3600', formatdate(time.time() + 3600, usegmt=True)), 1):
        Claude.status, Claude.headers_out = 429, {'retry-after': wait}
        expect(m.read('claude'), ['claude: no reading: Claude limits how often this can be read', 'no window meter'], 'a 429')
        left = m.own('claude')['retryUntil'] / 1000 - time.time()
        expect(3500 < left <= 3600, True, f'the wait for {wait}, {left:.0f}s')
        m.read('claude')
        expect(len(Claude.asked), asked, 'requests inside the wait')
        m.forget('claude')


def doubles_the_wait(m):
    Claude.status = 500
    waits = (60, 120, 240, 480, 900, 900)
    for wanted in waits:
        m.read('claude')
        own = m.own('claude')
        left = own['retryUntil'] / 1000 - time.time()
        expect(wanted - 5 < left <= wanted, True, f'wait {wanted}, got {left:.0f}s')
        m.path('.claude', 'quota', 'claude.json', {**own, 'retryUntil': 0})
    expect(len(Claude.asked), len(waits), 'requests')


def names_what_is_wrong_with_codex(m):
    for message, reason in (
        ('chatgpt authentication required to read rate limits', 'codex is logged in with an API key, which has no plan limits'),
        ('codex account authentication required to read rate limits', 'codex is not logged in'),
        ('failed: 401 Unauthorized', 'the Codex login expired. Log in again with: codex login'),
        ('failed: 429 Too Many Requests', 'Codex limits how often this can be read'),
        (f'https://chatgpt.com/usage refused {CODEX_TOKEN}', 'codex said: https://chatgpt.com/usage refused …'),
    ):
        m.codex({'error': {'code': -32600, 'message': message}})
        expect(m.read('codex'), [f'codex: no reading: {reason}', 'no window meter'], message)
        m.forget('codex')
    m.codex('hang')
    started = time.time()
    expect(m.read('codex')[0], 'codex: no reading: codex gave no answer in 3 seconds', 'a hung codex')
    expect(time.time() - started < 12, True, f'a hung codex is cut off, after {time.time() - started:.0f}s')
    m.forget('codex')
    os.remove(os.path.join(m.shims, 'codex'))
    expect(m.read('codex')[0], 'codex: no reading: codex is not installed', 'no codex')


def an_answer_it_cannot_use_still_ends_in_a_decision(m):
    m.extension('codex', [('session', 99, at(3600))])
    for body, name in ((b'HTTP/1.0 200 OK\r\nContent-Length: 500\r\n\r\n{"limits":', 'IncompleteRead'),
                       (b'not http at all\r\n', 'BadStatusLine'), (b'HTTP/1.0 200 OK\r\n\r\nnot json', 'JSONDecodeError'),
                       (b'HTTP/1.0 200 OK\r\n\r\n{"limits": 7}', 'TypeError')):
        Claude.body = body
        lines = m.read('claude,codex')
        expect((lines[0], lines[-2]), (f'claude: no reading: claude gave no answer that this script can use ({name})',
                                       'pause: codex session 99%'), name)
        expect(m.own('claude')['retryUntil'] / 1000 > time.time(), True, f'a wait after {name}')
        m.forget('claude')
    Claude.body = {'limits': [{'kind': 'session', 'percent': 95, 'resets_at': '2026-13-01T00:00:00Z'}]}
    expect(m.read('claude')[-2:], ['pause: claude session 95%', 'return none'], 'an impossible date')
    m.extension('codex', [])
    m.codex('not text')
    expect(m.read('codex')[0], 'codex: no reading: codex ended before it answered', 'text that is not UTF-8')


def a_refused_login_is_asked_about_once(m):
    Claude.status = 401
    m.codex({'error': {'code': -32603, 'message': 'failed: 401 Unauthorized'}})
    refused = m.read('claude,codex')
    expect(refused[-1], 'no window meter', 'both logins refused')
    for provider in ('claude', 'codex'):
        own = m.own(provider)
        m.path('.claude', 'quota', f'{provider}.json', {**own, 'refusedAt': own['refusedAt'] - 20000})
    expect(m.read('claude,codex'), refused, 'a second run within two minutes')
    expect((len(Claude.asked), m.codex_count()), (1, 1), 'requests of both runs')
    Claude.status = 200
    m.codex(codex_answer(30, 1))
    expect([line.split(':')[0] for line in m.read('claude,codex', '--new')],
           ['claude weekly', 'codex session', 'codex weekly', 'carry on'], 'a new login on both')


def a_broken_token_is_neither_sent_nor_shown(m):
    m.env['CLAUDE_CODE_OAUTH_TOKEN'] = 'given-token\r\n'
    expect((m.read('claude')[-1], Claude.asked), ('carry on: the tightest window is claude weekly 1%', ['Bearer given-token']),
           'a line break after the token')
    m.forget('claude')
    m.env['CLAUDE_CODE_OAUTH_TOKEN'] = 'given\r\ntoken-in-two-lines'
    expect(m.read('claude'), ['claude: no reading: claude gave no answer that this script can use (ValueError)', 'no window meter'],
           'a line break inside the token')
    expect(len(Claude.asked), 1, 'requests with a token that cannot be sent')


def names_what_is_wrong_with_the_claude_login(m):
    m.path('.claude', '.credentials.json', {'claudeAiOauth': {'accessToken': TOKEN, 'expiresAt': 1000}})
    expect('out of date' in m.read('claude')[0], True, 'an old login')
    os.remove(os.path.join(m.home, '.claude', '.credentials.json'))
    expect(m.read('claude')[0], 'claude: no reading: no Claude Code login was found', 'no login')
    expect(Claude.asked, [], 'requests with no usable login')


def leaves_the_extensions_alone(m):
    planted = m.extension('claude', [('weekly', 9, at(90000))], age=600)
    before = os.stat(planted).st_mtime_ns
    m.read('claude,codex')
    expect((os.listdir(os.path.dirname(planted)), os.stat(planted).st_mtime_ns), (['usage.json'], before), 'the folder')
    expect(os.path.exists(os.path.join(m.home, 'cache-codex')), False, 'a new extension folder')


def waits_by_the_clock(m):
    code, out, _ = m.run('wait', iso(at(-120)))
    expect((code, out.startswith('RESET ')), (0, True), 'a time that has passed')
    child = m.start('wait', iso(at(600)))
    time.sleep(1)
    child.send_signal(signal.SIGTERM)
    _, err = child.communicate(timeout=10)
    expect((child.returncode, err.startswith('WAIT STOPPED by SIGTERM')), (1, True), 'a signal')
    for bad in ('soon', iso(at(90000)), 'none'):
        expect(m.run('wait', bad)[0], 1, f'wait {bad}')
    expect(m.run('read', 'gemini')[0], 2, 'an unknown provider')


CASES = (pauses_on_either_provider, other_meters_never_gate, asks_when_the_extension_has_nothing_current,
         an_old_file_or_a_passed_reset_is_not_used, reads_the_older_claude_fields,
         numbers_from_before_a_reset_are_never_a_fallback, runs_at_once_make_one_request, waits_when_told_to,
         keeps_the_wait_of_the_server, doubles_the_wait, names_what_is_wrong_with_codex,
         an_answer_it_cannot_use_still_ends_in_a_decision, a_refused_login_is_asked_about_once,
         a_broken_token_is_neither_sent_nor_shown, names_what_is_wrong_with_the_claude_login,
         leaves_the_extensions_alone, waits_by_the_clock)


def copies(problems):
    found = {}
    for profile in discover('scripts'):
        path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'quota.py')
        if not os.access(path, os.X_OK):
            problems.append(f'{profile}: scripts/quota.py is missing or not executable')
            continue
        with open(path, encoding='utf-8') as handle:
            found.setdefault(handle.read(), path)
    if len(found) > 1:
        problems.append('scripts/quota.py differs between profiles. make the copies identical')
    return list(found.values())


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-quota-script.py [rules]', file=sys.stderr)
        return 2
    problems = []
    scripts = copies(problems)
    if not scripts:
        problems.append(vacuous('scripts'))
    server = ThreadingHTTPServer(('127.0.0.1', 0), Claude)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for script in scripts:
        for case in CASES:
            machine = Machine(script, f'http://127.0.0.1:{server.server_port}/')
            try:
                case(machine)
            except (AssertionError, OSError, subprocess.TimeoutExpired) as error:
                problems.append(f'{case.__name__}: {error}')
            finally:
                machine.scratch.cleanup()
    server.shutdown()
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    if not problems:
        print(f'ok  quota.py: {len(CASES)} cases')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
