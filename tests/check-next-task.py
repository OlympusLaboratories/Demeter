#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO, discover, vacuous

RULES = """tests/check-next-task.py

  drives .claude/scripts/next-task.py, which orders the tickets for the
  next-task skill, on planted tickets, a planted HOME and a stub claude. no
  real session and no Linear is read.

  copies     every profile that owns .claude/scripts ships the same executable
             next-task.py
  order      priority, then a subtask whose parent is already begun, then the
             number of open tickets of the list that wait for it through any
             chain, then the lowest number, so X-9 comes before X-10
  groups     a closed ticket and one outside the list are never suggested, but
             an open blocker outside the list still blocks. a parent is never
             suggested: it is in no group while a subtask of the list is open,
             and in held when only closing it is left or its open subtasks are
             outside the list
  triage     a ticket in triage is in held, unless the input says "triage": true,
             as it does for a view that the user named. then it is ordered like
             any other open ticket, and a session, its closed subtasks, an
             earlier phase or a blocker still keep it back
  phases     no ticket is suggested while one of an earlier phase is open: in
             triage, blocked, in progress, a parent, or outside the list. the
             later ticket is in later_phase, also when a blocker holds it too,
             and "phase" names the open tickets it waits for. a closed one holds
             nothing. a ticket with no phase neither waits nor holds, and
             "phase" names it. phase 0 is a phase
  sessions   a session has a ticket by its folder, its name, a typed
             /fix-linear, a skill call, or the "where" of a session elsewhere.
             a ticket that is only mentioned is not taken: a live planning
             session named one ticket 65 times and never started it, and a
             conversation summary can quote the typed command. X-40 is not
             X-404, and neither is AX-404. a parent that a session has is shown
  no session a ticket whose state is started is in progress with no session,
             and is never suggested
  failure    a bad input exits 2 and names what is wrong. a missing claude, one
             that fails and one that prints no JSON each exit 1. none of them
             prints a result, because an empty list would read as "nothing is
             in progress"

  NOT caught: a new version of Claude Code that stores a typed command or a
  skill call in another form. the records here are planted in the form of today
"""
STUB = f"#!{sys.executable}\n" + """import os, sys
if sys.argv[1:] != ['agents', '--json']:
    sys.exit(f'unexpected: {sys.argv[1:]}')
print(open(os.environ['LISTED']).read())
sys.exit(int(os.environ['ENDS_WITH']))
"""


def ticket(ident, state='backlog', priority='High', **more):
    return {'id': ident, 'state': state, 'priority': priority, **more}


def session(ident, where='/work/app', name='planning'):
    return {'sessionId': ident, 'cwd': where, 'name': name, 'status': 'idle'}


def typed(command, args):
    return {'type': 'user', 'message': {'content': f'<command-message>{command}</command-message>\n'
                                                   f'<command-name>/{command}</command-name>\n'
                                                   f'<command-args>{args}</command-args>'}}


def called(skill, args):
    return {'type': 'assistant', 'message': {'content': [
        {'type': 'tool_use', 'name': 'Skill', 'input': {'skill': skill, 'args': args}}]}}


class Machine:
    def __init__(self, script):
        self.script = script
        self.scratch = tempfile.TemporaryDirectory()
        self.home = self.scratch.name
        self.records = os.path.join(self.home, '.claude', 'projects', '-work-app')
        os.makedirs(self.records)
        self.programs = os.path.join(self.home, 'bin')
        os.makedirs(self.programs)
        stub = os.path.join(self.programs, 'claude')
        self.write(stub, STUB)
        os.chmod(stub, 0o755)

    def write(self, path, text):
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
        return path

    def record(self, ident, *lines):
        self.write(os.path.join(self.records, f'{ident}.jsonl'),
                   '\n'.join(line if isinstance(line, str) else json.dumps(line) for line in lines))

    def run(self, given, listed='[]', ends_with=0, path=None, this=''):
        source = self.write(os.path.join(self.home, 'tickets.json'),
                            given if isinstance(given, str) else json.dumps(given))
        return subprocess.run([sys.executable, self.script, source], capture_output=True, text=True, timeout=30, env={
            'HOME': self.home, 'PATH': self.programs if path is None else path, 'ENDS_WITH': str(ends_with),
            'LISTED': self.write(os.path.join(self.home, 'listed.json'), listed), 'CLAUDE_CODE_SESSION_ID': this})

    def ask(self, *tickets, live=(), elsewhere=(), this='', **more):
        done = self.run({'tickets': tickets, 'sessions': elsewhere, **more}, json.dumps(live), this=this)
        assert done.returncode == 0, f'exit {done.returncode}: {done.stderr.strip()}'
        return json.loads(done.stdout)


def expect(actual, wanted, what):
    assert actual == wanted, f'{what}: got {actual}, expected {wanted}'


def ids(rows):
    return [row['id'] for row in rows]


def holders(answer):
    return {row['id']: [one['name'] for one in row['sessions']] for row in answer['in_progress']}


def priority_comes_first(m):
    waits = [ticket(f'X-{number}', blocked_by=['X-1']) for number in range(20, 24)]
    names = ('Low', 'No priority', 'Medium', 'Urgent', 'High')
    free = [ticket(f'X-{number}', priority=name) for number, name in enumerate(names, 1)]
    expect(ids(m.ask(*free, *waits)['workable']), ['X-4', 'X-5', 'X-3', 'X-1', 'X-2'], 'the order of the priorities')


def a_begun_parent_comes_next(m):
    waits = [ticket('X-30', blocked_by=['X-1'])]
    parents = [ticket('X-10'), ticket('X-20')]
    free = [ticket('X-1', parent='X-10'), ticket('X-2', parent='X-20')]
    expect(ids(m.ask(*parents, *free, *waits)['workable']), ['X-1', 'X-2'], 'no parent begun')
    for what, sibling, live in (
            ('a closed subtask', ticket('X-3', 'completed', parent='X-20'), []),
            ('a closed subtask outside the list', ticket('X-3', 'canceled', None, parent='X-20', outside=True), []),
            ('a started subtask', ticket('X-3', 'started', parent='X-20'), []),
            ('a subtask that a session has', ticket('X-3', parent='X-20'), [session('a', name='X-3')])):
        found = m.ask(*parents, *free, *waits, sibling, live=live)['workable']
        expect([(row['id'], row['parent_begun']) for row in found], [('X-2', True), ('X-1', False)], what)
    urgent = ticket('X-4', priority='Urgent')
    closed = ticket('X-3', 'completed', parent='X-20')
    expect(ids(m.ask(*parents, *free, closed, urgent)['workable'])[0], 'X-4', 'a higher priority with no parent')


def the_most_waiting_tickets_come_next(m):
    found = m.ask(ticket('X-1'), ticket('X-2', blocked_by=['X-1']), ticket('X-3', blocked_by=['X-1']),
                  ticket('X-5'), ticket('X-6', blocked_by=['X-5']), ticket('X-7', blocked_by=['X-6']),
                  ticket('X-8', blocked_by=['X-7', 'X-6']))
    expect([(row['id'], row['unblocks']) for row in found['workable']], [('X-5', 3), ('X-1', 2)], 'a chain')
    found = m.ask(ticket('X-1'), ticket('X-2', blocked_by=['X-1'], outside=True),
                  ticket('X-3', 'completed', blocked_by=['X-1']), ticket('X-4'))
    expect([(row['id'], row['unblocks']) for row in found['workable']], [('X-1', 0), ('X-4', 0)],
           'a closed ticket and one outside the list')
    expect(ids(m.ask(ticket('X-10'), ticket('X-9'), ticket('X-100'))['workable']), ['X-9', 'X-10', 'X-100'], 'a tie')


def a_circle_of_blockers_ends(m):
    found = m.ask(ticket('X-1', blocked_by=['X-2']), ticket('X-2', blocked_by=['X-1']))
    expect((found['workable'], ids(found['blocked'])), ([], ['X-1', 'X-2']), 'two tickets that block each other')


def a_parent_is_never_suggested(m):
    found = m.ask(ticket('X-1'), ticket('X-2', parent='X-1'))
    expect((ids(found['workable']), found['held']), (['X-2'], []), 'a parent with an open subtask')
    found = m.ask(ticket('X-1'), ticket('X-2', 'completed', parent='X-1'))
    expect((found['workable'], ids(found['held'])), ([], ['X-1']), 'a parent with every subtask closed')
    found = m.ask(ticket('X-1'), ticket('X-2', parent='X-1', outside=True))
    expect((found['workable'], ids(found['held'])), ([], ['X-1']), 'a parent whose open subtask is outside the list')
    assert 'X-2' in found['held'][0]['why'], 'the subtask outside the list is not named'


def the_state_decides_the_group(m):
    found = m.ask(ticket('X-1', 'triage'), ticket('X-2', 'unstarted'), ticket('X-3', 'completed'),
                  ticket('X-4', 'canceled'), ticket('X-5', 'duplicate'), ticket('X-6', 'backlog', None, outside=True),
                  ticket('X-7', blocked_by=['X-6', 'X-3']), ticket('X-8', blocked_by=['X-3', 'X-4', 'X-5']))
    expect(ids(found['workable']), ['X-2', 'X-8'], 'the free tickets')
    expect(ids(found['held']), ['X-1'], 'a ticket in triage')
    expect(found['blocked'], [{'id': 'X-7', 'blocked_by': ['X-6']}], 'an open blocker outside the list')


def a_named_view_suggests_its_triage_tickets(m):
    listed = [ticket('X-1', 'triage', 'Low', phase=0), ticket('X-2', phase=0), ticket('X-3', 'triage', 'Urgent', phase=0),
              ticket('X-4', 'triage', phase=0, blocked_by=['X-2']), ticket('X-5', 'triage', phase=1),
              ticket('X-6', 'triage', phase=0), ticket('X-7', 'completed', parent='X-6'), ticket('X-8', 'triage'),
              ticket('X-9', 'triage', outside=True)]
    live = [session('a', name='X-8')]
    found = m.ask(*listed, live=live, triage=True)
    expect(ids(found['workable']), ['X-3', 'X-2', 'X-1'], 'the free tickets of a named view')
    expect([ids(found[group]) for group in ('in_progress', 'blocked', 'later_phase', 'held')],
           [['X-8'], ['X-4'], ['X-5'], ['X-6']], 'what keeps a ticket in triage back')
    assert 'subtask' in found['held'][0]['why'], 'a parent in triage is held for its state'
    for more in ({}, {'triage': False}):
        found = m.ask(*listed, live=live, **more)
        expect((ids(found['workable']), ids(found['held'])), (['X-2'], ['X-1', 'X-3', 'X-4', 'X-5', 'X-6']),
               f'any other list, with {more}')


def a_later_phase_waits_for_every_earlier_ticket(m):
    later = [ticket('X-10', priority='Urgent', phase=1), ticket('X-11', phase=1, blocked_by=['X-10']),
             ticket('X-20', phase=2)]
    found = m.ask(ticket('X-1', priority='Low', phase=0), *later)
    expect(ids(found['workable']), ['X-1'], 'the free tickets')
    expect([(row['id'], row['phase']) for row in found['later_phase']], [('X-10', 1), ('X-11', 1), ('X-20', 2)],
           'the tickets of a later phase')
    expect((found['blocked'], found['phase']), ([], {'current': 0, 'open': ['X-1'], 'without': []}), 'the wait')
    for what, first, live in (
            ('in triage', [ticket('X-1', 'triage', phase=0)], []),
            ('started', [ticket('X-1', 'started', phase=0)], []),
            ('in a session', [ticket('X-1', phase=0)], [session('a', name='X-1')]),
            ('blocked by a ticket with no phase', [ticket('X-1', phase=0, blocked_by=['X-3']),
                                                   ticket('X-3', 'started', outside=True)], []),
            ('a parent that only needs closing', [ticket('X-1', phase=0),
                                                  ticket('X-2', 'completed', phase=0, parent='X-1')], []),
            ('outside the list', [ticket('X-1', phase=0, outside=True)], [])):
        found = m.ask(*first, *later, live=live)
        expect((found['workable'], ids(found['later_phase'])), ([], ['X-10', 'X-11', 'X-20']), what)
        expect(found['phase']['open'], ['X-1'], f'the open ticket of the earlier phase, {what}')


def a_closed_phase_opens_the_next_one(m):
    states = ('completed', 'canceled', 'duplicate')
    closed = [ticket(f'X-{number}', state, phase=0) for number, state in enumerate(states)]
    found = m.ask(*closed, ticket('X-10', phase=1), ticket('X-11', phase=1, blocked_by=['X-10']),
                  ticket('X-20', phase=2))
    expect((ids(found['workable']), ids(found['blocked']), ids(found['later_phase'])), (['X-10'], ['X-11'], ['X-20']),
           'the next phase')
    expect((found['phase']['current'], found['phase']['open']), (1, ['X-10', 'X-11']), 'the current phase')


def a_ticket_with_no_phase_neither_waits_nor_holds(m):
    found = m.ask(ticket('X-1', phase=1), ticket('X-2'), ticket('X-3', phase=None), ticket('X-4', outside=True),
                  ticket('X-5', 'completed'))
    expect(ids(found['workable']), ['X-1', 'X-2', 'X-3'], 'the free tickets')
    expect(found['phase'], {'current': 1, 'open': ['X-1'], 'without': ['X-2', 'X-3']}, 'the tickets with no phase')
    expect(m.ask(ticket('X-1'), ticket('X-2', 'completed', phase=0))['phase'], None, 'a list with no open phase')


def a_later_phase_that_is_in_progress_or_held_is_shown_there(m):
    found = m.ask(ticket('X-1', phase=0), ticket('X-2', phase=1), ticket('X-3', 'triage', phase=1),
                  live=[session('a', name='X-2')])
    expect((holders(found), ids(found['held']), found['later_phase']), ({'X-2': ['X-2']}, ['X-3'], []), 'the groups')


def each_way_a_session_has_a_ticket(m):
    m.record('typed', typed('fix-linear', 'X-3 --review true'))
    m.record('called', called('fix-linear', 'X-4'))
    live = [session('folder', '/work/app/.claude/worktrees/someone/x-1', 'by folder'),
            session('named', name='Work on X-2'), session('typed', name='by typing'), session('called', name='by call'),
            session('none', name='asks which is next')]
    found = m.ask(*[ticket(f'X-{number}') for number in range(1, 6)], live=live, this='none')
    expect(holders(found), {'X-1': ['by folder'], 'X-2': ['Work on X-2'], 'X-3': ['by typing'], 'X-4': ['by call']},
           'the tickets that a session has')
    expect(ids(found['workable']), ['X-5'], 'what is left')
    expect([(one['name'], one['this']) for one in found['other_sessions']], [('asks which is next', True)],
           'the session with no ticket')


def a_mention_is_not_a_start(m):
    quoted = typed('fix-linear', 'X-1')['message']['content']
    m.record('reader', {'type': 'user', 'message': {'content': 'is X-1 blocked? run /fix-linear X-1 later'}},
             {'type': 'user', 'message': {'content': [{'type': 'text', 'text': f'The user ran {quoted}'}]}},
             {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': quoted}]}},
             typed('next-task', 'X-1 fix-linear'), called('plan-tasks', 'X-1 fix-linear'))
    found = m.ask(ticket('X-1'), live=[session('reader')])
    expect(ids(found['workable']), ['X-1'], 'a ticket that is only mentioned')
    expect([one['name'] for one in found['other_sessions']], ['planning'], 'the session that mentions it')


def an_id_is_matched_whole(m):
    found = m.ask(ticket('X-40'), ticket('X-404'), ticket('AX-404'), live=[session('a', name='X-404')])
    expect(holders(found), {'X-404': ['X-404']}, 'the ticket of the session')
    expect(ids(found['workable']), ['X-40', 'AX-404'], 'the other tickets')
    found = m.ask(ticket('X-404'), ticket('AX-404'), live=[session('a', name='AX-404')])
    expect(ids(found['workable']), ['X-404'], 'the ticket of another team')


def odd_records_do_not_stop_it(m):
    m.record('odd', 'fix-linear {broken', '["fix-linear"]', {'note': 'fix-linear'}, {'message': 'fix-linear'},
             {'type': 'user', 'message': {'content': ['fix-linear', {'type': 'text'},
                                                      {'type': 'image', 'text': None}]}},
             {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Skill', 'input': None}]},
              'note': 'fix-linear'}, typed('fix-linear', 'X-1'))
    expect(holders(m.ask(ticket('X-1'), live=[session('odd')])), {'X-1': ['planning']}, 'the start after odd records')


def a_session_elsewhere_counts(m):
    rows = [{'name': 'X-1 on the other machine', 'status': 'busy', 'where': 'Remote Control'},
            {'name': 'cloud run', 'status': 'idle', 'where': 'cloud, works on X-2'}, {'name': 'dinner'}]
    found = m.ask(ticket('X-1'), ticket('X-2'), ticket('X-3'), elsewhere=rows)
    expect(holders(found), {'X-1': ['X-1 on the other machine'], 'X-2': ['cloud run']}, 'the sessions elsewhere')
    expect((ids(found['workable']), [one['name'] for one in found['other_sessions']]), (['X-3'], ['dinner']),
           'what is left')


def a_parent_that_a_session_has_is_shown(m):
    found = m.ask(ticket('X-1'), ticket('X-2', parent='X-1'), live=[session('a', name='X-1')])
    expect((holders(found), ids(found['workable'])), ({'X-1': ['X-1']}, ['X-2']), 'the parent and its subtask')


def a_ticket_outside_the_list_does_not_hide_its_session(m):
    found = m.ask(ticket('X-1', blocked_by=['X-2']), ticket('X-2', outside=True), live=[session('a', name='X-2')])
    expect([one['name'] for one in found['other_sessions']], ['X-2'], 'the session on a ticket outside the list')


def two_sessions_that_look_the_same_stay_apart(m):
    m.record('one', typed('fix-linear', 'X-1'))
    found = m.ask(ticket('X-1'), live=[session('one'), session('two')])
    expect((len(found['in_progress'][0]['sessions']), len(found['other_sessions'])), (1, 1), 'the two sessions')


def nothing_can_start(m):
    found = m.ask(ticket('X-1', 'started'), ticket('X-2', blocked_by=['X-1']), ticket('X-3'),
                  ticket('X-4', blocked_by=['X-2', 'X-3']), live=[session('a', name='X-3')])
    expect(found['workable'], [], 'the free tickets')
    expect([(row['id'], len(row['sessions']), row['unblocks']) for row in found['in_progress']],
           [('X-1', 0, 2), ('X-3', 1, 1)], 'the tickets in progress')
    expect(found['blocked'], [{'id': 'X-2', 'blocked_by': ['X-1']}, {'id': 'X-4', 'blocked_by': ['X-2', 'X-3']}],
           'the blocked tickets')


def a_bad_input_is_named(m):
    for given, named in (
            ('not json', 'tickets.json'), ([], 'JSON object'), ({'tickets': [{'state': 'backlog'}]}, 'an id'),
            ({'tickets': [ticket('X')]}, 'an id'), ({'tickets': [ticket('X-1'), ticket('X-1')]}, 'X-1 is there twice'),
            ({'tickets': [ticket('X-1', 'Backlog')]}, "the state 'Backlog'"),
            ({'tickets': [ticket('X-1', priority=2)]}, 'the priority 2'),
            ({'tickets': [ticket('X-1', phase='Phase 1')]}, "the phase 'Phase 1'"),
            ({'tickets': [ticket('X-1', phase=True)]}, 'the phase True'),
            ({'tickets': [ticket('X-1', blocked_by='X-2')]}, 'not a list'),
            ({'tickets': [ticket('X-1', blocked_by=['X-2'])]}, 'X-1 names X-2'),
            ({'tickets': [ticket('X-1', parent='X-3')]}, 'X-1 names X-3'),
            ({'tickets': [], 'sessions': [{'status': 'busy'}]}, '"sessions"'),
            ({'tickets': [], 'triage': 'false'}, '"triage"')):
        done = m.run(given)
        expect((done.returncode, done.stdout), (2, ''), f'the input {given}')
        assert named in done.stderr, f'the input {given}: {named!r} is not in {done.stderr!r}'


def an_unread_session_list_gives_no_result(m):
    given = {'tickets': [ticket('X-1')]}
    for what, options in (('no claude', {'path': ''}), ('a claude that fails', {'ends_with': 3}),
                          ('no JSON', {'listed': 'Please log in'}), ('another form', {'listed': '[{"name": "a"}]'})):
        done = m.run(given, **options)
        expect((done.returncode, done.stdout), (1, ''), what)
        assert 'no ticket is known to be free' in done.stderr, f'{what}: {done.stderr!r}'


CASES = (priority_comes_first, a_begun_parent_comes_next, the_most_waiting_tickets_come_next, a_circle_of_blockers_ends,
         a_parent_is_never_suggested, the_state_decides_the_group, a_named_view_suggests_its_triage_tickets,
         a_later_phase_waits_for_every_earlier_ticket,
         a_closed_phase_opens_the_next_one, a_ticket_with_no_phase_neither_waits_nor_holds,
         a_later_phase_that_is_in_progress_or_held_is_shown_there, each_way_a_session_has_a_ticket,
         a_mention_is_not_a_start, an_id_is_matched_whole, odd_records_do_not_stop_it, a_session_elsewhere_counts,
         a_parent_that_a_session_has_is_shown, a_ticket_outside_the_list_does_not_hide_its_session,
         two_sessions_that_look_the_same_stay_apart, nothing_can_start, a_bad_input_is_named,
         an_unread_session_list_gives_no_result)


def copies(problems):
    found = {}
    for profile in discover('scripts'):
        path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'next-task.py')
        if not os.access(path, os.X_OK):
            problems.append(f'{profile}: scripts/next-task.py is missing or not executable')
            continue
        with open(path, encoding='utf-8') as handle:
            found.setdefault(handle.read(), path)
    if len(found) > 1:
        problems.append('scripts/next-task.py differs between profiles. make the copies identical')
    return list(found.values())


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-next-task.py [rules]', file=sys.stderr)
        return 2
    problems = []
    scripts = copies(problems)
    if not discover('scripts'):
        problems.append(vacuous('scripts'))
    for script in scripts:
        for case in CASES:
            machine = Machine(script)
            try:
                case(machine)
            except (AssertionError, OSError, ValueError, LookupError, subprocess.TimeoutExpired) as error:
                problems.append(f'{case.__name__}: {error}')
            finally:
                machine.scratch.cleanup()
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    if not problems:
        print(f'ok  next-task.py: {len(CASES)} cases')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
