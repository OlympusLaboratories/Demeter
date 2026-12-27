#!/usr/bin/env python3
import glob
import json
import os
import re
import subprocess
import sys

PRIORITIES = ('Urgent', 'High', 'Medium', 'Low', 'No priority')
OPEN = ('triage', 'backlog', 'unstarted', 'started')
CLOSED = ('completed', 'canceled', 'duplicate')
HELP = '''next-task.py - which tickets can start now, in what order, and which a live session already has.

  next-task.py <tickets>.json    print the groups below as JSON
  next-task.py help              print this

The input is a JSON object with two lists and one switch.

"tickets" has one object for each ticket:
  id          required, such as "ENG-123"
  state       required, Linear's statusType
  priority    Urgent, High, Medium, Low or No priority. Required on an open ticket of the list
  parent      the id of its parent ticket
  blocked_by  the ids of the tickets that block it
  phase       the number in its phase label, such as 1 for "Phase 1". Leave it out with no label
  outside     true for a ticket that the list itself does not hold: a parent, a subtask, a blocker
              or an open one of an earlier phase. It is never suggested
Every id in parent and blocked_by needs an object of its own.

"sessions" is optional. It holds the live sessions that this machine cannot list, such as Remote
Control and cloud ones, each with a "name", a "status" and a "where". The script finds the
sessions of this machine itself.

"triage" is optional. true orders the tickets in triage like any other open ticket, for a list that
is a view the user named. Without it they are held.

An open ticket is in the first of these groups that fits:
  in_progress  a live session has it, or its state is started
  held         it is in triage and "triage" is not true, or it is a parent whose subtasks are all
               closed or all outside
  later_phase  a ticket of an earlier phase is still open, in any state, in the list or outside it
  blocked      a ticket in blocked_by is still open
  workable     the rest, best first
A parent with an open subtask in the list is in no group unless a live session has it, because
its subtasks are the work.

workable is ordered by priority, then a subtask whose parent already has a subtask closed or in
progress, then the number of open tickets that wait for it, directly or through others, then the
lowest ticket number. A wait for a phase is not in that number.

"phase" is null when no open ticket has one. Otherwise "current" is the lowest phase with an open
ticket, "open" lists the tickets that must close before the next phase starts, and "without" lists
the open tickets of the list with no phase, which neither wait for a phase nor hold one.

A session has a ticket when its folder, its name or its "where" holds the id, or when it started
fix-linear with it. "this" is true on the session that ran the script. "other_sessions" lists the
live sessions with no ticket in in_progress.

Exit 2 is a bad input and exit 1 is a session list that could not be read. Neither prints a result.
'''
IDENT = re.compile(r'[A-Za-z][A-Za-z0-9]*-\d+')
TYPED = re.compile(r'\s*(?:<command-message>[^<]*</command-message>\s*)?'
                   r'<command-name>/fix-linear</command-name>\s*<command-args>([^<]*)')


def named(one):
    return [*(one.get('blocked_by') or []), *filter(None, [one.get('parent')])]


def problems(given):
    if not isinstance(given, dict):
        return ['the input is not a JSON object']
    tickets, elsewhere = given.get('tickets'), given.get('sessions') or []
    if not isinstance(tickets, list) or not all(
            isinstance(one, dict) and IDENT.fullmatch(str(one.get('id'))) for one in tickets):
        return ['"tickets" is not a list of objects that each have an id such as "ENG-123"']
    if not isinstance(elsewhere, list) or not all(
            isinstance(one, dict) and one.get('name') and isinstance(one['name'], str) for one in elsewhere):
        return ['"sessions" is not a list of objects that each have a name']
    if type(given.get('triage', False)) is not bool:
        return ['"triage" is not true or false']
    ids = [one['id'] for one in tickets]
    found = [f'{one} is there twice' for one in sorted({one for one in ids if ids.count(one) > 1})]
    for one in tickets:
        if one.get('state') not in OPEN + CLOSED:
            found.append(f'{one["id"]} has the state {one.get("state")!r}, not one of {", ".join(OPEN + CLOSED)}')
        elif one['state'] in OPEN and not one.get('outside') and one.get('priority') not in PRIORITIES:
            found.append(f'{one["id"]} has the priority {one.get("priority")!r}, not one of {", ".join(PRIORITIES)}')
        if type(one.get('phase')) not in (int, type(None)):
            found.append(f'{one["id"]} has the phase {one["phase"]!r}, not a number such as 1')
        if not isinstance(one.get('blocked_by') or [], list):
            found.append(f'{one["id"]} has a blocked_by that is not a list')
            continue
        found += [f'{one["id"]} names {other}, which has no object. add it with its state and outside: true'
                  for other in named(one) if other not in ids]
    return found


def starts(session):
    stored = glob.glob(os.path.expanduser(f'~/.claude/projects/*/{session}.jsonl'))
    for path in {os.path.realpath(one) for one in stored}:
        with open(path, encoding='utf-8', errors='replace') as handle:
            for line in handle:
                if 'fix-linear' not in line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                message = record.get('message') if isinstance(record, dict) else None
                content = message.get('content') if isinstance(message, dict) else None
                if isinstance(content, str):
                    content = [{'type': 'text', 'text': content}]
                for part in content or []:
                    if not isinstance(part, dict):
                        continue
                    typed = record.get('type') == 'user' and TYPED.match(str(part.get('text')))
                    called = part.get('input') if part.get('name') == 'Skill' else None
                    if typed:
                        yield typed[1]
                    elif isinstance(called, dict) and called.get('skill') == 'fix-linear':
                        yield str(called.get('args'))


def sessions(elsewhere):
    listed = subprocess.run(['claude', 'agents', '--json'], capture_output=True, text=True, timeout=60)
    if listed.returncode:
        raise ValueError(listed.stderr.strip() or f'claude agents --json ended with exit {listed.returncode}')
    for one in json.loads(listed.stdout):
        yield ({'name': one.get('name'), 'status': one.get('status'), 'where': one['cwd'],
                'this': one['sessionId'] == os.environ.get('CLAUDE_CODE_SESSION_ID')},
               '\n'.join([one['cwd'], one.get('name') or '', *starts(one['sessionId'])]))
    for one in elsewhere:
        yield {**one, 'this': False}, f'{one["name"]}\n{one.get("where") or ""}'


def rank(tickets, live, triage):
    by_id = {one['id']: one for one in tickets}
    still_open = {one['id'] for one in tickets if one['state'] in OPEN}
    phases = {one['id']: one['phase'] for one in tickets if one['id'] in still_open and one.get('phase') is not None}
    current = min(phases.values(), default=None)
    children, waiting, busy = {}, {}, {}
    for one in tickets:
        children.setdefault(one.get('parent'), []).append(one['id'])
        for blocker in one.get('blocked_by') or []:
            waiting.setdefault(blocker, []).append(one['id'])
    for ident in still_open:
        whole = re.compile(rf'(?<![A-Za-z0-9]){re.escape(ident)}(?!\d)', re.I)
        busy[ident] = [session for session, text in live if whole.search(text)]

    def unblocks(ident):
        reached, queue = {ident}, [ident]
        while queue:
            fresh = set(waiting.get(queue.pop(), [])) & still_open - reached
            reached |= fresh
            queue += fresh
        return sum(not by_id[one].get('outside') for one in reached - {ident})

    def taken(ident):
        return bool(busy.get(ident)) or by_id[ident]['state'] == 'started'

    def begun(ident):
        parent = by_id[ident].get('parent')
        return bool(parent) and any(one not in still_open or taken(one) for one in children[parent])

    groups = {'workable': [], 'in_progress': [], 'blocked': [], 'later_phase': [], 'held': []}
    for one in tickets:
        ident = one['id']
        if ident not in still_open or one.get('outside'):
            continue
        subtasks = [child for child in children.get(ident, []) if child in still_open]
        if subtasks and not busy[ident]:
            if all(by_id[child].get('outside') for child in subtasks):
                why = f'its open subtasks are not in the list: {", ".join(subtasks)}'
                groups['held'].append({'id': ident, 'why': why})
            continue
        blockers = [blocker for blocker in one.get('blocked_by') or [] if blocker in still_open]
        if taken(ident):
            groups['in_progress'].append({'id': ident, 'state': one['state'], 'sessions': busy[ident],
                                          'unblocks': unblocks(ident)})
        elif one['state'] == 'triage' and not triage:
            groups['held'].append({'id': ident, 'why': 'in triage'})
        elif ident in children:
            groups['held'].append({'id': ident, 'why': 'every subtask is closed, so only closing it is left'})
        elif ident in phases and phases[ident] > current:
            groups['later_phase'].append({'id': ident, 'phase': phases[ident]})
        elif blockers:
            groups['blocked'].append({'id': ident, 'blocked_by': blockers})
        else:
            groups['workable'].append({'id': ident, 'priority': one['priority'], 'parent': one.get('parent'),
                                       'parent_begun': begun(ident), 'unblocks': unblocks(ident)})
    groups['workable'].sort(key=lambda one: (PRIORITIES.index(one['priority']), not one['parent_begun'],
                                             -one['unblocks'], int(one['id'].rsplit('-', 1)[1])))
    shown = [session for one in groups['in_progress'] for session in one['sessions']]
    phase = {'current': current, 'open': [ident for ident in phases if phases[ident] == current],
             'without': [one['id'] for one in tickets
                         if one['id'] in still_open - set(phases) and not one.get('outside')]}
    others = [session for session, _ in live if not any(session is one for one in shown)]
    return {**groups, 'phase': phase if phases else None, 'other_sessions': others}


def main(argv):
    if argv[1:] == ['help']:
        print(HELP, end='')
        return 0
    if len(argv) != 2:
        print('usage: next-task.py <tickets>.json | help', file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding='utf-8') as handle:
            given = json.load(handle)
    except (OSError, ValueError) as error:
        print(f'{argv[1]}: {error}', file=sys.stderr)
        return 2
    wrong = problems(given)
    if wrong:
        print('\n'.join(wrong), file=sys.stderr)
        return 2
    try:
        live = list(sessions(given.get('sessions') or []))
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print(f'the live sessions could not be read, so no ticket is known to be free: {error!r}', file=sys.stderr)
        return 1
    print(json.dumps(rank(given['tickets'], live, given.get('triage')), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
