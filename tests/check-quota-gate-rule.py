#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

FENCE = re.compile(r'^\s*```')

STEP_0C_START = re.compile(r'^## Step 0c:')
STEP_0D_START = re.compile(r'^## Step 0d\b')
RULE_13_START = re.compile(r'^13\. \*\*Pause on purpose')
RULE_14_START = re.compile(r'^14\. ')
PAUSE_STEP_4_START = re.compile(r'^## Step 4: Arm the Return')
PAUSE_STEP_5_START = re.compile(r'^## Step 5\b')
UNPAUSE_STEP_4_START = re.compile(r'^## Step 4: Check There Is Budget')
UNPAUSE_STEP_5_START = re.compile(r'^## Step 5\b')

WINDOW_GROUP_DEF = re.compile(r'whose\s+group\s+is\s+session\s+or\s+weekly', re.I)
TIGHTEST_WINDOW = re.compile(r'tightest\s+window\s+meter', re.I)
NEVER_A_LIST_OF_IDS = re.compile(r'key\s+on\s+group,\s+never\s+on\s+a\s+list\s+of\s+ids', re.I)
NO_WINDOW_SAY_SO = re.compile(
    r'no\s+window\s+meter\s+at\s+all,\s+say\s+so\s+in\s+one\s+line', re.I)
NO_WINDOW_ROW = re.compile(r'no\s+window\s+meter\s+present\s+at\s+all', re.I)
ABSENCE_NOT_HEALTHY = re.compile(
    r'never\s+read\s+the\s+absence\s+as\s+a\s+healthy\s+value', re.I)
FIVE_HOUR_NULL = re.compile(r'legacy\s+five_hour\s+field\s+null', re.I)
STEP_0C_NO_ASKING = re.compile(
    r'do\s+not\s+ask\s+the\s+user\s+whether\s+to\s+spend\s+any\s+meter', re.I)
WEEKLY_NO_RETURN = re.compile(
    r'weekly-group\s+pause\s+pings\s+and\s+stops;\s+it\s+never\s+arms\s+a\s+return', re.I)

RULE_13_NO_ASKING = re.compile(
    r'no\s+meter\s+is\s+ever\s+a\s+question\s+to\s+ask\s+the\s+user', re.I)
RULE_13_NO_WINDOW = re.compile(
    r'where\s+the\s+file\s+carries\s+no\s+window\s+meter', re.I)

PAUSE_SESSION_GROUP = re.compile(r'only\s+for\s+a\s+session-group\s+window', re.I)
PAUSE_OTHER_WINDOW = re.compile(
    r'any\s+other\s+window\s+is\s+the\s+user\'s\s+call:\s*ping\s+and\s+stop', re.I)
PAUSE_KEY_ON_GROUP = re.compile(
    r'key\s+this\s+on\s+the\s+meter\'s\s+group\s+rather\s+than\s+on\s+an\s+id', re.I)

UNPAUSE_BY_GROUP = re.compile(
    r'read\s+it\s+by\s+group\s+rather\s+than\s+by\s+the\s+id\s+session', re.I)

ID_KEYED_GATE = re.compile(r'session\s+is\s+the\s+only\s+meter', re.I)
ID_KEYED_ROW = re.compile(r'session\s+at\s+90%\s+used\s+or\s+more', re.I)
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
                      session or weekly), keying on group is required and a
                      list of ids refused, the no-window-meter row and the
                      say-so-in-one-line rule both present, the absence
                      refused as a healthy value, the measurement kept, the
                      asking prohibition kept, and a weekly pause stated not
                      to arm a return
  autopilot Rule 13   the same derivation, the asking prohibition widened to
                      every meter, and the no-window-meter clause
  pause Step 4        an armed return only for a session-group window, any
                      other window pinging and stopping, keyed on group
  unpause Step 4      the recorded window read by group and not by the id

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

the four regression patterns are pinned absent because the obvious partial
fix -- amend the meter and leave one id-keyed sentence standing -- reads in
review as a complete change. they cannot pass vacuously: every slice also
carries a present-half assertion, so deleting a section fails before the
absence is reached. the prose necessarily DISCUSSES the old behaviour ("Step
0c read `session` by name", "this account's cache carries no session
meter"), so none of the four can key on the bare word -- each names a
sentence shape the correct text cannot contain.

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

out of scope, deliberately

pause does not release the merging claim on the way down, which the ticket
names a separable mitigation. tools/claude-usage is read-only here, and the
probe above exonerates it: the meter is not being dropped, it is not being
sent.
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


def plain(section):
    text = '\n'.join(section)
    text = text.replace('`', '').replace('*', '')
    return re.sub(r'\s+', ' ', text)


def require(problems, label, text, pattern, what, why):
    if not pattern.search(text):
        problems.append(f'{label}: {what} is gone — {why}')


def refuse(problems, label, text, pattern, what, why):
    if pattern.search(text):
        problems.append(f'{label}: {what} is back — {why}')


def check_step_0c(problems, profile, lines):
    label = f'{profile}/autopilot Step 0c'
    section = slice_at(problems, label, '"Step 0c:" heading(s)', lines,
                       STEP_0C_START, (STEP_0D_START,))
    if section is None:
        return
    text = plain(section)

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
    require(problems, label, text, NO_WINDOW_ROW,
            'the table row for no window meter present',
            'without a third row the table has only pause and carry on, which '
            'is what made the absence take the carry-on row')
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


def check_autopilot(problems, profile):
    label = f'{profile}/autopilot'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'autopilot', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    check_step_0c(problems, profile, lines)
    check_rule_13(problems, profile, lines)
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    skills = discover('skills')
    if not skills:
        print('1 problem(s):')
        print(f'  {vacuous("skills")}')
        return 1

    problems = []
    checked = 0
    for profile in skills:
        ok = check_autopilot(problems, profile)
        ok = check_pause(problems, profile) and ok
        ok = check_unpause(problems, profile) and ok
        if ok:
            checked += 1

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: the quota gate checked in {checked} of {len(skills)} discovered '
          f'profile(s): {", ".join(skills)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
