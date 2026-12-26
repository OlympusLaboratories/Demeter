#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, merge_claim_label, vacuous

FENCE = re.compile(r'^\s*```')

STEP_0C_START = re.compile(r'^## Step 0c:')
NEXT = re.compile(r'^## Next\s*$')
RULE_13_START = re.compile(r'^13\. \*\*Pause on purpose')
RULE_14_START = re.compile(r'^14\. ')
PAUSE_STEP_4_START = re.compile(r'^## Step 4: Arm the Return')
PAUSE_STEP_5_START = re.compile(r'^## Step 5\b')
UNPAUSE_STEP_4_START = re.compile(r'^## Step 4: Check There Is Budget')
UNPAUSE_STEP_5_START = re.compile(r'^## Step 5\b')

WINDOW_GROUP_DEF = re.compile(r'whose\s+group\s+is\s+session\s+or\s+weekly', re.I)
TIGHTEST_WINDOW = re.compile(r'tightest\s+window\s+meter', re.I)
SELECTION_RULE = re.compile(
    r'takes\s+the\s+highest\s+percent\s+among\s+those\s+present', re.I)
FLOOR_ROW = re.compile(
    r'^\|\s*the\s+tightest\s+window\s+meter\s+at\s+90%\s+used\s+or\s+more\s*\|', re.I)
CARRY_ON_ROW = re.compile(
    r'^\|\s*the\s+tightest\s+window\s+meter\s+below\s+90%?\s*\|', re.I)
NO_WINDOW_TABLE_ROW = re.compile(
    r'^\|\s*no\s+window\s+meter\s+present\s+at\s+all\s*\|', re.I)
EXAMPLE_IDS = re.compile(r'no\s+window\s+meter\s+in\s+the\s+reading\s+\(([^)]*)\)', re.I)
WINDOW_GROUP_IDS = ('session', 'weekly')
REREAD_EVERY_BOUNDARY = re.compile(
    r're-taken\s+at\s+every\s+step\s+boundary', re.I)
GATE_CARVE_OUT = re.compile(
    r'the\s+one\s+carve-out\s+is\s+at\s+a\s+gate\s+you\s+are\s+already\s+'
    r'stopped\s+at', re.I)
CLAIM_RELEASED = re.compile(
    r'pause\s+leaves\s+the\s+merge\s+queue', re.I)
NEVER_A_LIST_OF_IDS = re.compile(r'key\s+on\s+group,\s+never\s+on\s+a\s+list\s+of\s+ids', re.I)
NO_WINDOW_SAY_SO = re.compile(
    r'no\s+window\s+meter\s+at\s+all,\s+say\s+so\s+in\s+one\s+line', re.I)
NO_WINDOW_ROW = re.compile(r'no\s+window\s+meter\s+present\s+at\s+all', re.I)
ABSENCE_NOT_HEALTHY = re.compile(
    r'never\s+read\s+the\s+absence\s+as\s+a\s+healthy\s+value', re.I)
FIVE_HOUR_NULL = re.compile(r'legacy\s+five_hour\s+field\s+null', re.I)
STEP_0C_NO_ASKING = re.compile(
    r'never\s+raise\s+a\s+question\s+whose\s+subject\s+is\s+a\s+quota\s+reading',
    re.I)
WEEKLY_NO_RETURN = re.compile(
    r'weekly-group\s+pause\s+pings\s+and\s+stops;\s+it\s+never\s+arms\s+a\s+return', re.I)

RULE_13_NO_ASKING = re.compile(
    r'never\s+raise\s+a\s+question\s+whose\s+subject\s+is\s+a\s+quota\s+reading',
    re.I)
RULE_13_NO_WINDOW = re.compile(
    r'where\s+the\s+reading\s+carries\s+no\s+window\s+meter', re.I)

PAUSE_SESSION_GROUP = re.compile(r'only\s+for\s+a\s+session-group\s+window', re.I)
PAUSE_OTHER_WINDOW = re.compile(
    r'any\s+other\s+window\s+is\s+the\s+user\'s\s+call:\s*ping\s+and\s+stop', re.I)
PAUSE_KEY_ON_GROUP = re.compile(
    r'key\s+this\s+on\s+the\s+meter\'s\s+group\s+rather\s+than\s+on\s+an\s+id', re.I)

UNPAUSE_BY_GROUP = re.compile(
    r'read\s+it\s+by\s+group\s+rather\s+than\s+by\s+the\s+id\s+session', re.I)

READ_CLAUDE = '~/.claude/scripts/quota.py read claude'
READ_RECORDED = '~/.claude/scripts/quota.py read <claude, or claude,codex>'
WAIT_FOR_RESET = "~/.claude/scripts/quota.py wait '<the time after return>'"
CACHE_FILE = 'usage.json'
STEP_0C_REVIEW_PROVIDER = re.compile(
    r'read\s+claude,codex\s+when\s+a\s+codex\s+review\s+is\s+the\s+next\s+step\s+or\s+is\s+running', re.I)
LIMIT_IS_A_READING = re.compile(
    r'a\s+review\s+that\s+stopped\s+on\s+a\s+usage\s+limit\s+is\s+a\s+reading\s+too', re.I)
NO_DIRECT_CALL = re.compile(r'never\s+call\s+a\s+usage\s+endpoint\s+yourself', re.I)
RULE_13_REVIEW_PROVIDER = re.compile(
    r'for\s+claude\s+and\s+for\s+codex\s+whenever\s+its\s+review\s+is\s+next\s+or\s+running', re.I)
UNPAUSE_EVERY_PROVIDER = re.compile(r'read\s+every\s+provider\s+the\s+state\s+file\s+records', re.I)

ID_KEYED_GATE = re.compile(r'session\s+is\s+the\s+only\s+meter', re.I)
ID_KEYED_IMPERATIVE = re.compile(
    r'the\s+meter\s+the\s+pause\s+decision\s+keys\s+on', re.I)
ID_KEYED_ROW = re.compile(r'session\s+at\s+90%\s+used\s+or\s+more', re.I)
ID_KEYED_FLOOR = re.compile(r'90%\s+of\s+the\s+session\s+window', re.I)
ID_KEYED_PAUSE_SCOPE = re.compile(r'only\s+for\s+the\s+session\s+window', re.I)
ID_KEYED_UNPAUSE_BULLET = re.compile(
    r'session\s*[—-]\s*the\s+window\s+that\s+reset', re.I)

RULES = """check-quota-gate-rule.py -- the pause gate derives its meter instead of naming one.

autopilot Step 0c paused a run at 90% of `session`, and this account's cache
carries ['weekly', 'scoped:Fable', 'spend'] -- no `session` meter at all.
seven readings across one day agreed, and six runs filed the defect
independently. an absent meter degrades to *below the floor*, which is
indistinguishable from a comfortable budget, so the gate silently took the
carry-on row on every check of every run.

what settled the cause was going past the cache to the source rather than
reasoning about the mapping:

  /api/oauth/usage  limits = [weekly_all 67%, weekly_scoped 0% (Fable)]
                    no session kind;  legacy five_hour = null
  spend             limit=null  cap=null  percent=0  used=$11.60

so the absence is upstream and permanent for this plan. both candidate
causes the cache cannot tell apart are answered by that one read: `percent`
is present and readable on both entries, so usage.ts's silent `continue`
is not implicated. the ticket's own claim that usage.ts:168's
legacyMeter(body, 'five_hour', ...) is where a renamed upstream kind lands
is false twice over -- the whole legacy block is guarded by
`if (meters.length === 0)`, unreachable the moment weekly maps, and
five_hour is null regardless. that line was the one thing that would have
made the defect self-healing.

what this checker pins, per discovered profile, over three skills

  autopilot Step 0c   the gate derives (tightest window meter, group is
                      session or weekly), the SELECTION RULE that makes
                      "tightest" mean anything, keying on group required and a
                      list of ids refused, ALL THREE pause-table rows, the
                      say-so-in-one-line rule, the absence refused as a healthy
                      value, the reading re-taken at every boundary rather than
                      latched, the worked example carrying NO window-group id,
                      the measurement kept, the asking prohibition with its one
                      named carve-out, a weekly pause stated not to arm a
                      return, and the merge queue named as pause Step 2's
                      to release rather than restated here
  autopilot Rule 13   the same derivation, the asking prohibition, the floor
                      stated as the window rather than the id, and the
                      no-window-meter clause
  pause Step 4        an armed return only for a session-group window, any
                      other window pinging and stopping, keyed on group. the
                      RELEASE is deliberately NOT asserted here: pause Step 2
                      owns it, guarded on merge_claim_label and ordered before
                      the state write, and this branch's own duplicate of it in
                      Step 4 was deleted rather than reworded
  unpause Step 4      the recorded window read by group and not by the id

one script answers for every provider

  the gate used to read one file, which the claude-usage extension writes, so a
  review that ran on Codex could die on a Codex limit with no pause and no
  return. scripts/quota.py now reads both providers, and check-quota-script.py
  drives it. this checker pins that the three skills use it:

  autopilot Step 0c   runs `quota.py read claude`, says when to read
                      `claude,codex`, treats a review that stopped on a limit as
                      a reading, and never calls a usage endpoint itself
  autopilot Rule 13   names both providers
  pause Step 4        waits with `quota.py wait`
  unpause Step 4      reads every provider the state file records

  a slice that names usage.json is refused. that file holds one provider's
  numbers, so reading it directly brings back a gate that cannot see the other.

three of those exist because the first draft of this change shipped them wrong
and a review panel found each one by reading the file rather than the diff.

the WORKED EXAMPLE assertion is the sharpest, and it is derived rather than
spelled out: the example's parenthesised ids are parsed and each is checked
against the window groups, so an illustration of the NO-window-meter row that
names `weekly` -- a window meter by the step's own definition just above
-- is reported, and an example that is gone is reported too. the first draft's example was `(weekly, scoped:Fable, spend)`,
which is this account's live cache id for id, so the one illustration of the
ungated row was a cache that must take the PAUSE row, and a run matching its
own ids against it would have stopped gating on precisely the account the
change exists to protect. a pattern on the example's text would have had to be
rewritten for every future plan; parsing the ids holds for any of them.

the RE-TAKEN assertion covers the other half of that paragraph. the first draft
said the run was ungated "for the rest of its life", which latches the gate off
on states that are transient rather than structural -- an empty or badly stale
cache while `retryUntil` forbids the one-shot fetch, or a snapshot whose only
meter is `spend`, both representable and both repaired by the next refresh that
a run which had stopped reading would never see. quota.py now asks the provider
itself when the shared reading is old, which leaves a provider that did not
answer as the transient state.

the CLAIM assertion tracks a MECHANISM that changed under this branch while it
was paused. OLY-389 replaced the forge-label claim with an atomic git ref queue,
so the sentence moved from 'releases the merge claim' to 'a pause leaves the
merge queue' and the pattern moved with it. The property did not change: letting
the gate fire on a weekly window is what makes a parked run's place in the
serialization hazardous, so the step has to say the run leaves it. Worth knowing
that this assertion is the one most likely to need the same treatment again -- it
pins a sentence about a mechanism this repository has now rebuilt once.

the CARVE-OUT assertion is pinned to the prohibition's own sentence and NOT to
the phrase, which is this checker's own shipped defect: the first version
matched `at a gate you are already stopped at`, and that phrase is the heading
of a subsection INSIDE the Step 0c slice, so the assertion could not fail. a
mutation deleting the carve-out from the prohibition passed with exit 0 under
an assertion bearing its name. that is *an assertion scoped to a slice is only
as strong as the slice*, which this repository has recorded twice before, and
it was caught by driving the mutation rather than by reading the pattern.

the agreement between the three is the property. Step 0c decides whether to
pause, pause decides whether anything comes back, and unpause decides what
counts as reset -- three files read at three different moments, and two of
them keying on different meters is how they come to disagree about which
window mattered. that disagreement is the second dependent this defect had.

why a test is owed at all

check-transform.py compares each copy against its counterpart ACROSS
profiles, so an identically wrong reading in all three is drift to nobody.
that is how an id-keyed gate survived six filings. nothing reachable from a
test observes a live quota reading, so this pins what the prose instructs
and never whether a run complied -- the same scope as check-plan-gate.py's
siblings among the prose checkers.

the absent half is the half that matters, and the unit decides whether it is
checkable

the six regression patterns are pinned absent because the obvious partial
fix -- amend the meter and leave one id-keyed sentence standing -- reads in
review as a complete change. they cannot pass vacuously: every slice also
carries a present-half assertion, so deleting a section fails before the
absence is reached. the prose necessarily DISCUSSES the old behaviour ("Step
0c read `session` by name", "this account's cache carries no session
meter"), so none of the six can key on the bare word -- each names a
sentence shape the correct text cannot contain.

Step 0c deleted TWO id-keyed sentences and the first draft pinned one of
them. the missed one was the imperative a run actually follows -- "Read
`session`. That is the meter the pause decision keys on, and the only one."
-- and restoring it verbatim beside the new derived prose left the checker
green with two rules disagreeing inside one slice. driven against the
original pattern it returned no match, so the RULES text above claimed to
catch a partial fix that in fact passed. Rule 13 states the FLOOR as well as
the meter, so reverting `90% of the session window` alone is its own
reversion and is pinned separately.

Rule 13's asking prohibition is asserted inside Rule 13's own slice, that
being the reversion with the best disguise: amending which meter the gate
reads while quietly dropping "never a question to ask" satisfies every other
assertion here and restores the stall this repository has already recorded
twice -- a run that asked whether to spend a review swarm at weekly 85%,
holding an approved change request one step from the merge. letting weekly
be the gate is only safe BECAUSE that prohibition stays, so the two move
together or not at all.

matching is over whitespace-normalised text with backticks and asterisks
stripped, because the shipped prose wraps these sentences across line breaks
and emphasises words inside them -- the obvious one-line pin returns zero
matches on text saying exactly the right thing, and stripping emphasis makes
the ABSENT assertions stronger rather than weaker, since bolding a word
cannot dodge them.

slices are bounded at both ends on content the checker independently
requires, headings are not sought inside fences, and the fence mask is
computed before BOTH anchor searches rather than only before the terminator
hunt -- the asymmetry that made four sibling checkers refuse a correct
repository when a fenced block quoted an anchor. an unterminated slice is an
error rather than a fallback to end of file.

zero discovered profiles is an error: that is the one state in which every
assertion above would pass vacuously. a profile shipping skills but missing
one of the three files is reported against that profile and the loop carries
on, rather than raising out of main() where every sibling reports a named
failure.

the one assertion that is not owed by every profile

  the sentence saying a pause leaves the merge queue is owed only where
  something has to leave one. a profile whose own merge_claim_label is empty is
  on a forge that serializes merges itself, so the sentence is refused there
  instead of required: in that copy it would send a pausing run to release a
  mutex it never took. which half a profile owes comes from
  profile_discovery.merge_claim_label, never from a name, and an unreadable key
  is reported rather than silently choosing a half. that is also why the
  discovery filter names scripts as well as skills - the seam this checker now
  reads lives in scripts/skill-env.sh.

  zero LABELLED profiles is an error too, and it is a different state from zero
  discovered ones: the profile list stays full, so the guard above does not
  fire, every profile takes the refusal branch, and the half that asserts the
  sentence is PRESENT is never reached. a seam that stopped answering would read
  as a clean run with "owed by (none)" in its own ok line. the sibling
  check-merge-queue.py already guards this; the asymmetry was the defect.

out of scope, deliberately

pause does not release the merging claim on the way down, which the ticket
names a separable mitigation. what quota.py prints is check-quota-script.py's to
drive.
"""


def fenced_mask(lines):
    mask = []
    inside = False
    for line in lines:
        if FENCE.match(line):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def read_lines(problems, label, path):
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}, but the profile ships '
                        f'.claude/skills')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def slice_at(problems, label, what, lines, start_re, end_res):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if start_re.match(line) and not mask[i]]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    start = starts[0]
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return lines[start:i]
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def unfenced(section):
    mask = fenced_mask(section)
    return [line for line, masked in zip(section, mask) if not masked]


def plain(section):
    text = '\n'.join(unfenced(section))
    text = text.replace('`', '').replace('*', '')
    return re.sub(r'\s+', ' ', text)


def plain_lines(section):
    out = []
    for line in unfenced(section):
        out.append(re.sub(r'\s+', ' ', line.replace('`', '').replace('*', '')))
    return out


def require(problems, label, text, pattern, what, why):
    if not pattern.search(text):
        problems.append(f'{label}: {what} is gone — {why}')


def refuse(problems, label, text, pattern, what, why):
    if pattern.search(text):
        problems.append(f'{label}: {what} is back — {why}')


def require_command(problems, label, section, command, why):
    if not any(line.strip() == command for line in section):
        problems.append(f'{label}: the command `{command}` is gone — {why}')
    if any(CACHE_FILE in line for line in section):
        problems.append(f'{label}: {CACHE_FILE} is read directly again — it holds '
                        f'one provider\'s numbers, so the gate cannot see the '
                        f'provider of the review')


def check_step_0c(problems, profile, lines, claimed):
    label = f'{profile}/autopilot Step 0c'
    section = slice_at(problems, label, '"Step 0c:" heading(s)', lines,
                       STEP_0C_START, (NEXT,))
    if section is None:
        return
    text = plain(section)

    require_command(problems, label, section, READ_CLAUDE,
                    'the script is the one reading that covers both providers')
    require(problems, label, text, STEP_0C_REVIEW_PROVIDER,
            'the rule that a Codex review adds Codex to the reading',
            'without it a review runs into a Codex limit that nothing watched, '
            'with no pause and no return')
    require(problems, label, text, LIMIT_IS_A_READING,
            'the rule that a review stopped by a usage limit leads to a pause',
            'a limit can be reached between two boundaries, and a run that '
            'treats it as an ordinary failure starts the review again into the '
            'same limit')
    require(problems, label, text, NO_DIRECT_CALL,
            'the refusal to call a usage endpoint',
            'the request limits are per account, so every extra caller slows '
            'the readings of every open editor and session')
    require(problems, label, text, TIGHTEST_WINDOW,
            'the "tightest window meter" reading',
            'the gate has to name what it reads without naming an id, and this '
            'is the formulation that does it')
    require(problems, label, text, WINDOW_GROUP_DEF,
            'the definition of a window meter by `group`',
            'without it a reader cannot tell which meters are candidates, and '
            'the obvious guess is the id list two bullets up')
    require(problems, label, text, NEVER_A_LIST_OF_IDS,
            'the refusal to key on a list of ids',
            'a written-down id list is the defect itself, and it is the one a '
            'later edit reaches for first')
    require(problems, label, text, SELECTION_RULE,
            'the rule saying the gate takes the highest percent among the '
            'window meters present',
            'it is what makes "tightest" mean anything — without it a reader '
            'can take the meter with the most headroom, and inverting it '
            'reinstates a gate that never fires on a plan carrying two '
            'window meters')

    rows = plain_lines(section)
    for pattern, what in ((FLOOR_ROW, 'the 90%-or-more pause row'),
                          (CARRY_ON_ROW, 'the below-90% carry-on row'),
                          (NO_WINDOW_TABLE_ROW, 'the no-window-meter row')):
        if not any(pattern.match(row) for row in rows):
            problems.append(
                f'{label}: {what} is gone from the pause table — the table is '
                f'where the gate\'s actions are stated, and requiring only the '
                f'row this change added pins the smallest part of it')

    require(problems, label, text, EXAMPLE_IDS,
            'the worked example of the no-window-meter reading',
            'its ids are checked below, and a missing example passes that check '
            'without being read')
    for match in EXAMPLE_IDS.finditer(text):
        named = [part.strip() for part in match.group(1).split(',')]
        window = [name for name in named if name in WINDOW_GROUP_IDS]
        if window:
            problems.append(
                f'{label}: the worked example of the no-window-meter reading '
                f'names {", ".join(window)}, which is a window meter by this '
                f'step\'s own definition — so the one illustration of the '
                f'ungated row is a cache that must take the pause row, and a '
                f'run matching its ids against it stops gating on exactly the '
                f'account that needs the gate')

    require(problems, label, text, REREAD_EVERY_BOUNDARY,
            'the statement that the no-window reading is re-taken at every '
            'step boundary',
            'without it the row reads as a latch, and a transient empty or '
            'stale cache disables the gate for the whole run where the '
            'per-boundary read would have recovered')
    require(problems, label, text, GATE_CARVE_OUT,
            'the carve-out naming the already-stopped gate',
            'the asking prohibition is absolute as written, and that step '
            'survives below it prescribing exactly the question it forbids — '
            'a reader holding both follows whichever they read last')
    if claimed:
        require(problems, label, text, CLAIM_RELEASED,
                'the instruction that a pause leaves the merge queue',
                'letting the gate fire on a weekly window is what made this '
                'reachable: a paused change request is open rather than '
                'abandoned, so prune cannot clear it on age, and a parked run '
                'holds both the mutex and a place in the order it is not using')
    else:
        refuse(problems, label, text, CLAIM_RELEASED,
               'the instruction that a pause leaves the merge queue',
               'this profile\'s own merge_claim_label is empty, so its forge '
               'serializes merges itself and no run here ever joins a queue to '
               'leave. the sentence would send a pausing run to release a mutex '
               'it never took')
    require(problems, label, text, NO_WINDOW_SAY_SO,
            'the rule that an absent window meter is said in one line',
            'the line is the whole value of that row — it is the only reading '
            'with no action attached, so without it the ungated state is '
            'unobservable')
    require(problems, label, text, ABSENCE_NOT_HEALTHY,
            'the refusal to read an absent meter as a healthy value',
            'an absent meter degrades to "below the floor", which is exactly '
            'how six runs saw a gate that had never fired')
    require(problems, label, text, FIVE_HOUR_NULL,
            'the measurement that the legacy five_hour field is null',
            'it is what makes the absence upstream and permanent rather than a '
            'stale file, and it refutes the one source line that would have '
            'made the defect self-healing')
    require(problems, label, text, STEP_0C_NO_ASKING,
            'the prohibition on asking the user whether to spend a meter',
            'letting weekly be the gate is only safe because this stays; '
            'dropping it restores the run that stalled an approved change '
            'request to ask about weekly spend')
    require(problems, label, text, WEEKLY_NO_RETURN,
            'the statement that a weekly-group pause arms no return',
            'it is what keeps Step 0c agreeing with pause, whose armed return '
            'is session-group only because a weekly window can be days out')

    refuse(problems, label, text, ID_KEYED_GATE,
           'the id-keyed sentence naming `session` as the only meter',
           'that sentence is the defect, and restoring it alongside a derived '
           'reading leaves two rules disagreeing in one slice')
    refuse(problems, label, text, ID_KEYED_IMPERATIVE,
           'the id-keyed imperative naming `session` as the meter the pause '
           'decision keys on',
           'this step deleted two id-keyed sentences and this is the other '
           'one — the instruction a run actually follows, so restoring it '
           'beside the derived prose puts the gate back on the id while every '
           'other assertion here still passes')
    refuse(problems, label, text, ID_KEYED_ROW,
           'the id-keyed 90% table row',
           'amending the prose and leaving the table keyed on the id is the '
           'partial fix that reads as a complete one')


def check_rule_13(problems, profile, lines):
    label = f'{profile}/autopilot Rule 13'
    section = slice_at(problems, label, '"13. Pause on purpose" rule(s)', lines,
                       RULE_13_START, (RULE_14_START,))
    if section is None:
        return
    text = plain(section)

    require(problems, label, text, WINDOW_GROUP_DEF,
            'the definition of the gating meter by `group`',
            'the rule is read on its own, away from Step 0c, so it carries the '
            'derivation rather than depending on the step being in context')
    require(problems, label, text, RULE_13_REVIEW_PROVIDER,
            'the statement that the reading covers the provider of the review',
            'the rule is read on its own, and Claude alone is the gate that '
            'missed every Codex limit')
    require(problems, label, text, RULE_13_NO_ASKING,
            'the prohibition on putting any meter to the user as a question',
            'this is the reversion with the best disguise — amending which '
            'meter the gate reads while dropping this reads in review as a '
            'tidy edit and restores the stall the rule was written for')
    require(problems, label, text, RULE_13_NO_WINDOW,
            'the clause covering a file with no window meter',
            'without it the rule prescribes nothing on the plan that produced '
            'the defect')

    refuse(problems, label, text, ID_KEYED_GATE,
           'the id-keyed sentence naming `session` as the only meter',
           'the acceptance criterion is that this rule is either still true or '
           'amended; leaving it is leaving a rule the gate no longer follows')
    refuse(problems, label, text, ID_KEYED_FLOOR,
           'the id-keyed floor naming 90% of the session window',
           'the rule states the floor as well as the meter, so reverting the '
           'floor alone puts the id back in the one sentence a reader skims')


def check_pause(problems, profile):
    label = f'{profile}/pause Step 4'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'pause', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    section = slice_at(problems, label, '"Step 4: Arm the Return" heading(s)',
                       lines, PAUSE_STEP_4_START, (PAUSE_STEP_5_START,))
    if section is None:
        return False
    text = plain(section)

    require_command(problems, label, section, WAIT_FOR_RESET,
                    'the script compares the clock with the reset time and '
                    'prints a line on every end, for either provider')
    require(problems, label, text, PAUSE_SESSION_GROUP,
            'the restriction of an armed return to a session-group window',
            'a return armed against a weekly window is an abandonment with a '
            'timer on it, not a pause')
    require(problems, label, text, PAUSE_OTHER_WINDOW,
            'the ping-and-stop route for any other window',
            'without it the step prescribes nothing on a plan whose only '
            'window is weekly, which is the plan that produced the defect')
    require(problems, label, text, PAUSE_KEY_ON_GROUP,
            'the instruction to key on the meter\'s `group`',
            'keying here on an id is the same defect as Step 0c\'s, and this '
            'step is where it would next be written down')

    refuse(problems, label, text, ID_KEYED_PAUSE_SCOPE,
           'the id-keyed "only for the session window" scope',
           'it names a meter this account does not have, so the step could '
           'never decide whether to arm anything')
    return True


def check_unpause(problems, profile):
    label = f'{profile}/unpause Step 4'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'unpause', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    section = slice_at(problems, label,
                       '"Step 4: Check There Is Budget" heading(s)', lines,
                       UNPAUSE_STEP_4_START, (UNPAUSE_STEP_5_START,))
    if section is None:
        return False
    text = plain(section)

    require_command(problems, label, section, READ_RECORDED,
                    'a resume that checks one provider can start a review into '
                    'the other\'s limit')
    require(problems, label, text, UNPAUSE_EVERY_PROVIDER,
            'the instruction to read every provider the state file records',
            'the pause and the resume have to look at the same providers')
    require(problems, label, text, WINDOW_GROUP_DEF,
            'the definition of the recorded window by `group`',
            'the resume half keying on a different meter from the pause half is '
            'how the two come to disagree about which window mattered')
    require(problems, label, text, UNPAUSE_BY_GROUP,
            'the instruction to read the window by `group` and not by the id',
            'this is the second dependent of the defect, and fixing Step 0c '
            'alone leaves it reading a meter that is not there')

    refuse(problems, label, text, ID_KEYED_UNPAUSE_BULLET,
           'the id-keyed bullet naming `session` as the window that reset',
           'it has nothing to confirm a reset against on a plan with no '
           'session window')
    return True


def check_autopilot(problems, profile, claimed):
    label = f'{profile}/autopilot'
    folder = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                          'autopilot')
    step = read_lines(problems, label, os.path.join(folder, 'budget.md'))
    rule = read_lines(problems, label, os.path.join(folder, 'SKILL.md'))
    if step is None or rule is None:
        return False
    check_step_0c(problems, profile, step, claimed)
    check_rule_13(problems, profile, rule)
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    skills = discover('skills', 'scripts')
    if not skills:
        print('1 problem(s):')
        print(f'  {vacuous("skills", "scripts")}')
        return 1

    problems = []
    checked = 0
    claiming = []
    for profile in skills:
        try:
            claimed = bool(merge_claim_label(profile))
        except ValueError as error:
            problems.append(f'{error}, so whether Step 0c owes the merge-queue '
                            f'sentence cannot be derived')
            continue
        if claimed:
            claiming.append(profile)
        ok = check_autopilot(problems, profile, claimed)
        ok = check_pause(problems, profile) and ok
        ok = check_unpause(problems, profile) and ok
        if ok:
            checked += 1

    if not claiming:
        problems.append('no discovered profile carries a non-empty '
                        'merge_claim_label, so the merge-queue sentence is '
                        'refused everywhere and nothing asserted that it is '
                        'present in the copy that owes it')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    silent = [name for name in skills if name not in claiming]
    print(f'ok: the quota gate checked in {checked} of {len(skills)} discovered '
          f'profile(s): {", ".join(skills)}. the merge-queue sentence is owed by '
          f'{", ".join(claiming) if claiming else "(none)"} and refused in '
          f'{", ".join(silent) if silent else "(none)"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
