#!/usr/bin/env python3
import contextlib
import fcntl
import getpass
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

USAGE = """usage: quota.py read <providers> [--new]    providers: claude, codex, or claude,codex
       quota.py wait <time>                  time: what "read" printed after "return"

read prints one line for each meter, then one decision line:

  pause            a session or weekly window is at 90% or more. A "return" line
                   follows: the time to come back, or "none" when a weekly window
                   is at 90% or a reset time is not known.
  carry on         every window that was read is below 90%
  no window meter  nothing to decide on. The lines above say why

--new asks the provider even when a reading of the last few minutes is on disk.
Use it when a limit was just hit.

wait ends one minute after that time, by the clock, with a RESET line. A WAIT
STOPPED line means that something ended it early.
"""
FLOOR = 90
WINDOW_GROUPS = ('session', 'weekly')
OWN_MAX_AGE_MS = 120_000
NEW_MAX_AGE_MS = 10_000
ANSWER_SECONDS = 20
MIN_BACKOFF_MS = 60_000
MAX_BACKOFF_MS = 15 * 60_000
DAY_MINUTES = 24 * 60
LONGEST_WAIT_SECONDS = 24 * 60 * 60
RESET_BUFFER_SECONDS = 60
CLAUDE_URL = 'https://api.anthropic.com/api/oauth/usage'
KEYCHAIN_SERVICE = 'Claude Code-credentials'
LIKE_A_TOKEN = re.compile(r'[\w.-]{25,}')
CLAUDE_KINDS = {'session': 'session', 'weekly_all': 'weekly', 'weekly_scoped': 'scoped'}


class NoReading(Exception):
    def __init__(self, reason, asked=False, retry_after_ms=None, refused=False):
        super().__init__(reason)
        self.asked = asked
        self.retry_after_ms = retry_after_ms
        self.refused = refused


def now_ms():
    return int(time.time() * 1000)


def number(value):
    try:
        found = float(value)
    except (TypeError, ValueError):
        return None
    return found if abs(found) < float('inf') and not isinstance(value, bool) else None


def meter(group, label, percent, resets_at):
    return {'group': group, 'label': label, 'percent': percent, 'resetsAt': resets_at}


def iso_to_ms(text):
    match = re.match(r'(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:?\d\d)$', str(text or ''))
    if not match:
        return None
    zone = match.group(3).replace('Z', '+0000').replace(':', '')
    try:
        return int(datetime.strptime(f'{match.group(1)} {match.group(2)} {zone}', '%Y-%m-%d %H:%M:%S %z').timestamp() * 1000)
    except ValueError:
        return None


def ms_to_iso(ms):
    return (datetime(1970, 1, 1) + timedelta(milliseconds=ms)).strftime('%Y-%m-%dT%H:%M:%SZ')


def stored_claude_login():
    file = os.path.expanduser('~/.claude/.credentials.json')
    find = ['security', 'find-generic-password', '-s', KEYCHAIN_SERVICE]
    keychain = [[*find, '-a', getpass.getuser(), '-w'], [*find, '-w']] if sys.platform == 'darwin' else []
    for command in keychain:
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            yield subprocess.run(command, capture_output=True, text=True, timeout=10, check=True).stdout
    with contextlib.suppress(OSError):
        with open(file, encoding='utf-8') as handle:
            yield handle.read()


def claude_token():
    given = os.environ.get('CLAUDE_CODE_OAUTH_TOKEN', '').strip()
    if given:
        return given
    for text in stored_claude_login():
        try:
            login = json.loads(text)['claudeAiOauth']
            token, expires = login['accessToken'], number(login.get('expiresAt'))
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if token and expires is not None and expires <= now_ms() + 60_000:
            raise NoReading('the Claude Code login is out of date. Claude Code renews it the next time you use it')
        if token:
            return token
    raise NoReading('no Claude Code login was found')


def retry_after_ms(header):
    seconds = number(header)
    if seconds is None and header:
        with contextlib.suppress(TypeError, ValueError):
            seconds = parsedate_to_datetime(header).timestamp() - time.time()
    return None if seconds is None else max(0, int(seconds * 1000))


def read_claude():
    request = urllib.request.Request(CLAUDE_URL, headers={
        'Authorization': f'Bearer {claude_token()}',
        'anthropic-beta': 'oauth-2025-04-20',
        'Accept': 'application/json',
    })
    try:
        with urllib.request.urlopen(request, timeout=ANSWER_SECONDS) as answer:
            body = json.load(answer)
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise NoReading('the Claude Code login was refused', refused=True) from None
        reason = 'Claude limits how often this can be read' if error.code == 429 else f'Claude answered HTTP {error.code}'
        raise NoReading(reason, True, retry_after_ms(error.headers.get('retry-after'))) from None
    body = body if isinstance(body, dict) else {}
    meters = []
    for limit in body.get('limits') or []:
        group, percent = CLAUDE_KINDS.get(limit.get('kind')), number(limit.get('percent'))
        if group and percent is not None:
            model = (limit.get('scope') or {}).get('model') or {}
            label = model.get('display_name') or model.get('id') or 'one model' if group == 'scoped' else group.capitalize()
            meters.append(meter(group, label, percent, iso_to_ms(limit.get('resets_at'))))
    if not meters:
        for key, group in (('five_hour', 'session'), ('seven_day', 'weekly')):
            window = body.get(key) or {}
            percent = number(window.get('utilization'))
            if percent is not None:
                meters.append(meter(group, group.capitalize(), percent, iso_to_ms(window.get('resets_at'))))
    return meters


def kill_group(leader):
    with contextlib.suppress(OSError):
        os.killpg(leader.pid, signal.SIGKILL)


def ask_codex():
    shims = os.path.join(os.environ.get('MISE_DATA_DIR') or os.path.expanduser('~/.local/share/mise'), 'shims')
    env = {**os.environ, 'PATH': os.pathsep.join(filter(None, [os.environ.get('PATH'), shims]))}
    client = {'clientInfo': {'name': 'demeter-quota', 'title': None, 'version': '1'}, 'capabilities': None}
    requests = [
        {'id': 1, 'method': 'initialize', 'params': client},
        {'method': 'initialized'},
        {'id': 2, 'method': 'account/rateLimits/read', 'params': {'excludeResetCreditDetails': True}},
    ]
    try:
        codex = subprocess.Popen(['/usr/bin/env', 'codex', 'app-server', '--disable', 'plugins'], cwd='/', env=env,
                                 encoding='utf-8', errors='replace', start_new_session=True,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError as error:
        raise NoReading(f'codex does not start: {error}') from None
    deadline = threading.Timer(ANSWER_SECONDS, kill_group, [codex])
    deadline.start()
    try:
        with contextlib.suppress(OSError):
            codex.stdin.write(''.join(f'{json.dumps(request)}\n' for request in requests))
            codex.stdin.flush()
        for line in codex.stdout:
            with contextlib.suppress(ValueError, AttributeError):
                answer = json.loads(line)
                if answer.get('id') == 2 and 'method' not in answer:
                    return answer
    finally:
        with contextlib.suppress(OSError):
            codex.stdin.close()
        with contextlib.suppress(subprocess.TimeoutExpired):
            codex.wait(2)
        deadline.cancel()
        kill_group(codex)
        codex.stdout.close()
        codex.wait()
    if codex.returncode == 127:
        raise NoReading('codex is not installed')
    if codex.returncode == -signal.SIGKILL:
        raise NoReading(f'codex gave no answer in {ANSWER_SECONDS} seconds', True)
    raise NoReading('codex ended before it answered', True)


def read_codex():
    answer = ask_codex()
    error = answer.get('error')
    if error:
        message = LIKE_A_TOKEN.sub('…', ' '.join(str(error.get('message')).split()))[:200]
        if 'chatgpt authentication required' in message:
            raise NoReading('codex is logged in with an API key, which has no plan limits')
        if 'authentication required' in message:
            raise NoReading('codex is not logged in')
        if re.search(r'\b401\b', message):
            raise NoReading('the Codex login expired. Log in again with: codex login', refused=True)
        if re.search(r'\b429\b', message):
            raise NoReading('Codex limits how often this can be read', True)
        raise NoReading(f'codex said: {message}', True)
    result = answer.get('result') or {}
    by_id = result.get('rateLimitsByLimitId') or {}
    main = by_id.get('codex') or result.get('rateLimits') or {}
    meters = []
    for limit in [main, *(each for name, each in by_id.items() if name != 'codex')]:
        for key in ('primary', 'secondary'):
            window = limit.get(key) or {}
            percent, minutes, resets = (number(window.get(name)) for name in ('usedPercent', 'windowDurationMins', 'resetsAt'))
            if percent is None or minutes is None:
                continue
            length = f'{round(minutes / DAY_MINUTES)}d' if minutes >= DAY_MINUTES else f'{round(minutes / 60)}h'
            group = 'scoped' if limit is not main else 'session' if minutes < DAY_MINUTES else 'weekly'
            name = 'Codex' if limit is main else limit.get('limitName') or 'one model'
            meters.append(meter(group, f'{name} {length}', percent, None if resets is None else int(resets * 1000)))
    return meters


READERS = {'claude': read_claude, 'codex': read_codex}


def extension_file(provider):
    override = os.environ.get(f'{provider.upper()}_USAGE_CACHE_DIR')
    caches = os.path.expanduser('~/Library/Caches') if sys.platform == 'darwin' else (
        os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache'))
    return os.path.join(override or os.path.join(caches, f'{provider}-usage'), 'usage.json')


def load(path):
    try:
        with open(path, encoding='utf-8') as handle:
            record = json.load(handle)
        snapshot = record.get('snapshot') or {}
        return {
            'meters': [meter(each['group'], each['label'], float(each['percent']), number(each.get('resetsAt')))
                       for each in snapshot.get('meters') or []],
            'fetchedAt': number(snapshot.get('fetchedAt')) or number(record.get('updatedAt')) or 0,
            'intervalMs': number(record.get('intervalMs')) or OWN_MAX_AGE_MS,
            'retryUntil': number(record.get('retryUntil')) or 0,
            'failures': int(number(record.get('failures')) or 0),
            'notice': record.get('notice'),
            'signIn': bool(record.get('signIn')),
            'refusedAt': number(record.get('refusedAt')) or 0,
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {'meters': [], 'fetchedAt': 0, 'intervalMs': 0, 'retryUntil': 0, 'failures': 0, 'notice': None, 'signIn': False,
                'refusedAt': 0}


def still_true(record):
    now = now_ms()
    return bool(record['meters']) and not any(
        each['resetsAt'] and record['fetchedAt'] < each['resetsAt'] <= now for each in record['meters'])


def fresh(record, max_age_ms):
    return still_true(record) and now_ms() - record['fetchedAt'] < min(record['intervalMs'], max_age_ms)


def save(path, record):
    scratch = f'{path}.{os.getpid()}'
    with open(scratch, 'w', encoding='utf-8') as handle:
        json.dump(record, handle)
    os.replace(scratch, path)


def ask(provider):
    try:
        meters = READERS[provider]()
    except NoReading:
        raise
    except Exception as error:
        raise NoReading(f'{provider} gave no answer that this script can use ({type(error).__name__})', True) from None
    if not meters:
        raise NoReading(f'{provider} reported no limits', True)
    return meters


def reading(provider, max_age_ms):
    extension = load(extension_file(provider))
    if fresh(extension, max_age_ms):
        return extension, None
    folder = os.path.expanduser('~/.claude/quota')
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, f'{provider}.json')
    with open(os.path.join(folder, f'{provider}.lock'), 'w', encoding='utf-8') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        own = load(path)
        if fresh(own, max_age_ms):
            return own, None
        waiting = [each for each in (extension, own) if each['retryUntil'] > now_ms() and not each['signIn']]
        if waiting:
            reason = waiting[0]['notice'] or 'waiting after an error'
        elif now_ms() - own['refusedAt'] < min(OWN_MAX_AGE_MS, max_age_ms):
            reason = own['notice']
        else:
            try:
                meters = ask(provider)
                save(path, {'snapshot': {'meters': meters, 'fetchedAt': now_ms()}, 'intervalMs': OWN_MAX_AGE_MS})
                return load(path), None
            except NoReading as error:
                reason = str(error)
                kept = {'snapshot': {'meters': own['meters'], 'fetchedAt': own['fetchedAt']}, 'intervalMs': OWN_MAX_AGE_MS, 'notice': reason}
                if error.refused:
                    save(path, {**kept, 'refusedAt': now_ms()})
                if error.asked:
                    wait = error.retry_after_ms
                    if wait is None:
                        wait = min(MAX_BACKOFF_MS, MIN_BACKOFF_MS * 2 ** min(own['failures'], 10))
                    save(path, {**kept, 'retryUntil': now_ms() + wait, 'failures': own['failures'] + 1})
    last = max((extension, own), key=lambda each: each['fetchedAt'] if still_true(each) else -1)
    return (last if still_true(last) else None), reason


def read(providers, max_age_ms):
    windows = []
    for provider in providers:
        record, problem = reading(provider, max_age_ms)
        if problem and record:
            age = round((now_ms() - record['fetchedAt']) / 60_000)
            print(f'{provider}: these numbers are {age} minutes old, because there is no new reading: {problem}')
        elif problem:
            print(f'{provider}: no reading: {problem}')
        for each in record['meters'] if record else []:
            resets = f', resets {ms_to_iso(each["resetsAt"])}' if each['resetsAt'] else ''
            gate = each['group'] in WINDOW_GROUPS
            print(f'{provider} {each["group"]}: {each["label"]} {each["percent"]:g}% used{resets}{"" if gate else " (not a gate)"}')
            if gate:
                windows.append((provider, each))
    if not windows:
        print('no window meter')
        return
    provider, tightest = max(windows, key=lambda pair: pair[1]['percent'])
    named = f'{provider} {tightest["group"]} {tightest["percent"]:g}%'
    spent = [each for _, each in windows if each['percent'] >= FLOOR]
    if not spent:
        print(f'carry on: the tightest window is {named}')
        return
    print(f'pause: {named}')
    comes_back = all(each['group'] == 'session' and each['resetsAt'] for each in spent)
    print(f'return {ms_to_iso(max(each["resetsAt"] for each in spent)) if comes_back else "none"}')


def wait(text):
    target = iso_to_ms(text)
    if target is None:
        sys.exit(f'quota.py: not a time: {text}. Give the time that "read" printed after "return"')
    if target / 1000 - time.time() > LONGEST_WAIT_SECONDS:
        sys.exit(f'quota.py: {text} is more than a day away. Only a session window gets an automatic return')
    for name in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(name, lambda number, _: sys.exit(f'WAIT STOPPED by {signal.Signals(number).name} before {text}'))
    while time.time() < target / 1000 + RESET_BUFFER_SECONDS:
        time.sleep(min(30, max(0.1, target / 1000 + RESET_BUFFER_SECONDS - time.time())))
    print(f'RESET {text}: every window this pause waited for has reset. Run /unpause')


def main(argv):
    if argv == ['help'] or argv == ['--help']:
        print(USAGE, end='')
        return 0
    if argv[:1] == ['read'] and len(argv) > 1 and argv[2:] in ([], ['--new']):
        providers = list(dict.fromkeys(argv[1].split(',')))
        if all(provider in READERS for provider in providers):
            read(providers, NEW_MAX_AGE_MS if argv[2:] else float('inf'))
            return 0
    if len(argv) == 2 and argv[0] == 'wait':
        wait(argv[1])
        return 0
    print(USAGE, end='', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
