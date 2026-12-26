#!/usr/bin/env python3
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FENCE = re.compile(r'^\s*```')
HEADING = re.compile(r'^#')
SUBHEADING = re.compile(r'^#{2,}\s')
TOP_BULLET = re.compile(r'^- \S')
NUMBERED = re.compile(r'^\d+\. \S')

MODES_START = re.compile(r'^This skill runs in one of two \*\*modes\*\*')
STEP3_START = re.compile(r'^## Step 3: ')
STEP3B2_START = re.compile(r'^### 3b\.2 ')
STEP4_START = re.compile(r'^## Step 4: ')
NOT_RELAX_START = re.compile(r'^\*\*What it does NOT relax')
BRANCH1_START = re.compile(r'^1\. \*\*Unresolved threads exist')

FETCHED_NOT_SEEN = re.compile(
    r'decides\s+what\s+is\s+\*fetched\*,\s+never\s+what\s+is\s+\*seen\*', re.I)
MODE_A_SWEEPS = re.compile(r'sweep\s+the\s+conversation[^.]{0,80}?as\s+Mode\s+B\s+does', re.I)

STEP3_SWEEP = re.compile(r'sweep\s+the\s+conversation\s+exactly\s+as\s+Step\s+1B\s+does', re.I)
STEP3_MERGE = re.compile(r'merge\s+what\s+it\s+finds\s+into\s+the\s+same\s+queue', re.I)
STEP3_MODE_B_PLUS_FETCH = re.compile(r'Mode\s+B\s+plus\s+a\s+fetch', re.I)
STEP3_NEVER_DROP = re.compile(
    r'Never\s+present\s+one\s+source\s+while\s+silently\s+dropping\s+the\s+other', re.I)
STEP3_ONE_LIST = re.compile(r'one\s+numbered\s+list\s+whatever\s+the\s+sources', re.I)
STEP3_NO_THREAD_ID = re.compile(r'no\s+thread\s+ID\*\*\s+until\s+Step\s+3b\s+posts\s+it', re.I)

STEP3B2_MODE_A_HAS = re.compile(r'In\s+Mode\s+A\s+this\s+run\s+already\s+has\s+them', re.I)
STEP3B2_DOUBLE_POST = re.compile(r'double-post\s+would\s+come\s+from', re.I)

STEP4_STOP_EVERY = re.compile(
    r'Stop\s+only\s+when\s+every\s+source\s+came\s+up\s+empty', re.I)
STEP4_NAME_SOURCES = re.compile(r'name\s+the\s+sources\s+you\s+checked', re.I)
STEP4_NEVER_ALONE = re.compile(
    r'empty\s+thread\s+list\s+is\s+never\s+on\s+its\s+own\s+a\s+reason\s+to\s+stop', re.I)
STEP4_BOTH_MODES = re.compile(r'in\s+both\s+modes\.\*\*', re.I)
STEP4_OLD_STOP = re.compile(
    r'If\s+there\s+are\s+\*\*no\s+unresolved\s+threads\*\*\s+\(Mode\s+A\)', re.I)

NOT_RELAX_EVERY_SOURCE = re.compile(r'\*\*Every\s+source\s+empty\*\*', re.I)
NOT_RELAX_OLD = re.compile(r'\*\*No\s+unresolved\s+threads\s+at\s+all\*\*', re.I)

BRANCH1_NO_URL = re.compile(
    r'that\s+argument\s+string\s+and\s+nothing\s+else\s+—\s+no\s+'
    r'(?:pull|merge)\s+request\s+URL', re.I)
BRANCH1_FORM_STATED = re.compile(
    r'invocation\s+form\s+is\s+stated\s+rather\s+than\s+left\s+to\s+inference', re.I)
BRANCH1_URL_BUYS_NOTHING = re.compile(r'URL\s+also\s+buys\s+nothing', re.I)
BRANCH1_RESOLVES_FROM_BRANCH = re.compile(
    r'Step\s+3b\.1\s+resolves\s+the\s+(?:pull|merge)\s+request\s+from\s+the\s+branch', re.I)
BRANCH1_OLD_MODE_B_CLAIM = re.compile(r'its\s+Mode\s+B\s+reads\s+the\s+swarm', re.I)

RULES = """check-feedback-superset-rule.py -- the fix-feedback queue is a superset
in both modes.

fix-feedback picked its mode from the shape of its argument and the two modes
gathered from different places. a pull/merge request URL selected Mode A, whose
queue was a filter over the fetched threads; no URL selected Mode B, which also
swept the conversation. so a run holding a review-code swarm's confirmed
findings that passed the URL landed in Mode A and every finding was discarded,
silently, with the run reading as a clean review.

Step 3b could not save it. it applies to queue items with no thread ID, and in
Mode A the queue held no conversation findings at all, so there was nothing for
it to post.

two sightings, and the second is the one worth remembering

  on the OLY-89 run the request had no unresolved threads, so Step 4 said
  "nothing to work through" and stopped. four findings survived only because
  the operator re-read the mode table and switched by hand. bad, and loud.

  on the OLY-262 run the request carried ONE unresolved thread from the forge's
  own reviewer. the queue was not empty, so nothing stopped: it produced a
  queue of exactly one item and read as a normal, healthy round, with 17 of 18
  confirmed findings dropped and nothing anywhere saying so.

  an empty queue announces itself. a queue of one is indistinguishable from a
  quiet review. the swarm behind the first cost 21 agents and about 1.47M
  subagent tokens.

why a separate checker at all, and why the reason is sharper here than usual

  skills/fix-feedback/SKILL.md is on check-transform.py's TRANSFORM_EXEMPT
  list -- it documents the forge adapter's response shape, which is per-forge.
  so NOTHING compares its home copy against anything; only the two work copies
  are held byte-identical. this rule could be deleted from the home copy and
  run-all.sh, check-transform.py and CI would all stay green.

  that is wider than the familiar "an identical deletion across three copies is
  not drift" that earned check-review-mutation-rule.py and
  check-swarm-opt-in-rule.py theirs. autopilot/review-loop.md is not exempt, so its
  branch-1 assertions here are the usual case: an identical reversion in all
  three copies is not drift.

what each file owes, in every discovered profile

  fix-feedback, the mode list: that the argument decides what is FETCHED and
  never what is SEEN, and that Mode A's own bullet says it sweeps the
  conversation as Mode B does. the invariant and the bullet are pinned
  separately, because a reader who takes the mode from the bullet never reaches
  the paragraph.

  fix-feedback, Step 3: that it sweeps the conversation as Step 1B does and
  merges into the SAME queue; that Mode A is Mode B plus a fetch; that Step
  1B's never-drop-a-source rule and its one-numbered-list rule are both
  restated here rather than cited from a mode that gets skipped; and that a
  swept finding carries no thread ID until Step 3b posts it, which is the
  sentence that makes Step 3b reachable from this mode at all.

  fix-feedback, Step 3b.2: that Mode A's threads are already in hand, and that
  the merged queue is named as where a double-post would come from. this is the
  ticket's own review guidance -- the risk the superset introduces -- and an
  assertion that the risk is NAMED is the only mechanical form it has.

  fix-feedback, Step 4: that it stops only when every source came up empty,
  that it names the sources checked, that an empty thread list is never on its
  own a reason to stop, and that the one-numbered-list rule says "in both
  modes". the old Mode-A-only stop sentence is pinned ABSENT, because adding
  the new sentence beside the old one leaves the old one to be found -- the
  same hole check-swarm-opt-in-rule.py records for "should be offered".

  fix-feedback, the autonomous table: that the gate reads "Every source empty"
  and that "No unresolved threads at all" is gone. four places carried the
  single-source assumption, and a run told by Step 4 to check both sources and
  by this table that an empty thread list is the gate has been told both
  things.

  autopilot, Step 6 branch 1: that it names the invocation form with no URL,
  that it says why the form is stated rather than inferred, and that the URL
  buys nothing because Step 3b.1 resolves the request from the branch. the old
  mode-describing phrasing is pinned ABSENT: describing the mode it wanted
  without saying how to invoke it is the exact shape that produced both
  failures.

  that last assertion caught its own fix on the first run, which is the
  check-swarm-opt-in-rule.py citation trap arriving a second time: the new
  paragraph explaining the change quoted the old phrasing verbatim, so the
  checker failed in all three profiles on correct prose. the resolution is that
  skill's documented one -- PARAPHRASE the citation rather than guard it, since
  a guard written to exempt a quotation exempts the live case too. so keep
  branch 1's account of the old behaviour paraphrased; the verbatim wording
  lives in skills/AGENTS.md, which is the doc that owns the history and is not
  sliced here.

what it deliberately does not check

  that any run built the queue correctly. nothing reachable from a test
  observes a queue being assembled, which is the same reason the re-auth gate
  shipped without a Stop interlock and the same bound check-swarm-opt-in-rule.py
  writes down. this pins what the prose instructs.

  that a REWORDED rule is caught. the positive assertions are token searches,
  so prose keeping every token while reversing its sense passes. the five
  ABSENT assertions are the guards with teeth; the rest raise the cost of
  drifting back by accident.

slice boundaries

  every slice is bounded at BOTH ends on content this checker independently
  requires, because an assertion scoped to a slice is only as strong as the
  slice -- check-worktree-home-rule.py and check-swarm-opt-in-rule.py both
  record that. an unterminated slice is an error rather than a fallback to
  end-of-file, and NEITHER END is looked for inside a fenced block -- a shell
  comment in a fence would otherwise end a slice early, and a fenced example
  quoting an anchor would otherwise count as a second one.

  the start half was a shipped defect rather than a precaution. the mask was
  computed one line BELOW the start search, so it guarded the terminator and
  not the anchor, and a fenced quotation of any of this checker's six anchors
  failed a repository whose prose was entirely correct, with the message
  "2 ... line(s); expected exactly 1". measured by copying the real profiles/
  tree, planting a ```markdown quotation of each anchor above the real one and
  running main(): exit 0 before, exit 1 after, in all three profiles. the mask
  is now computed once, before the start search, and both searches consult it.

  the same half was fixed in check-scoped-variant-rule.py and left standing in
  this file, in check-swarm-opt-in-rule.py and in
  check-serialized-merge-rule.py -- five near-identical copies of slice_at,
  one of them repaired. hoisting the helpers into a shared module is what
  stops the next repair landing in one copy.

profiles are discovered

  from profile_discovery.discover('skills'), never written down. a fourth
  profile shipping its own skills is covered the day it lands, and zero
  discovered profiles is an error -- that being the one state in which every
  assertion above would pass vacuously. the pi profile excludes itself, its
  skills/ being a symlink into the home profile.

  a discovered profile may lack what a fixed list guaranteed, so a missing
  SKILL.md is reported against that profile and the loop carries on rather
  than raising out of main().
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
        problems.append(f'{label}: no file at {path}, but the profile ships its own '
                         'skills/ directory')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def slice_at(problems, label, what, lines, start_re, end_res):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    start = starts[0]
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return '\n'.join(lines[start:i])
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def want(problems, label, where, section, pattern, complaint):
    if not pattern.search(section):
        problems.append(f'{label}: {where} {complaint}')


def forbid(problems, label, where, section, pattern, complaint):
    if pattern.search(section):
        problems.append(f'{label}: {where} {complaint}')


def check_modes(problems, profile):
    label = f'{profile}/fix-feedback'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'fix-feedback', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"runs in one of two modes" line(s)',
                       lines, MODES_START, (HEADING,))
    if section is None:
        return 0

    want(problems, label, 'the mode list', section, FETCHED_NOT_SEEN,
         'does not state that the argument decides what is *fetched* and never what '
         'is *seen*; without the invariant the two modes are free to gather from '
         'different places again')
    want(problems, label, 'the mode list', section, MODE_A_SWEEPS,
         "does not say in Mode A's own bullet that it sweeps the conversation as "
         'Mode B does; a reader takes the mode from the bullet and never reaches '
         'the paragraph under it')
    return 1


def check_step3(problems, profile):
    label = f'{profile}/fix-feedback'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'fix-feedback', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"## Step 3:" heading(s)',
                       lines, STEP3_START, (re.compile(r'^## Step 3b'),))
    if section is None:
        return 0

    want(problems, label, 'Step 3', section, STEP3_SWEEP,
         "does not tell Mode A to sweep the conversation as Step 1B does; that "
         'sweep is the whole of the fix')
    want(problems, label, 'Step 3', section, STEP3_MERGE,
         'does not say the sweep merges into the SAME queue; a second list is the '
         'defect in a different shape')
    want(problems, label, 'Step 3', section, STEP3_MODE_B_PLUS_FETCH,
         'does not say Mode A is Mode B plus a fetch; the two modes reading as '
         'different kinds of thing is what let one gather less')
    want(problems, label, 'Step 3', section, STEP3_NEVER_DROP,
         "does not restate Step 1B's never-drop-a-source rule; citing it from a "
         'mode that gets skipped is where it already was')
    want(problems, label, 'Step 3', section, STEP3_ONE_LIST,
         "does not carry Step 1B's one-numbered-list rule")
    want(problems, label, 'Step 3', section, STEP3_NO_THREAD_ID,
         'does not say a swept finding has no thread ID until Step 3b posts it; '
         'that absence is what makes Step 3b reachable from this mode')
    return 1


def check_step3b2(problems, profile):
    label = f'{profile}/fix-feedback'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'fix-feedback', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"### 3b.2" heading(s)',
                       lines, STEP3B2_START, (SUBHEADING,))
    if section is None:
        return 0

    want(problems, label, 'Step 3b.2', section, STEP3B2_MODE_A_HAS,
         "does not say Mode A's threads are already in hand, so the step reads as "
         'prescribing a fetch this run has already made')
    want(problems, label, 'Step 3b.2', section, STEP3B2_DOUBLE_POST,
         'does not name the merged queue as where a double-post would come from; '
         'that is the risk the superset introduces and this check is its only '
         'mechanical form')
    return 1


def check_step4(problems, profile):
    label = f'{profile}/fix-feedback'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'fix-feedback', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"## Step 4:" heading(s)',
                       lines, STEP4_START, (re.compile(r'^## Step 5'),))
    if section is None:
        return 0

    want(problems, label, 'Step 4', section, STEP4_STOP_EVERY,
         'does not say to stop only when every source came up empty; an empty '
         'thread list alone is exactly the stop that discarded 17 findings')
    want(problems, label, 'Step 4', section, STEP4_NAME_SOURCES,
         'does not require naming the sources checked, so an empty queue cannot be '
         'told from a source nobody looked at')
    want(problems, label, 'Step 4', section, STEP4_NEVER_ALONE,
         'does not state that an empty thread list is never on its own a reason to '
         'stop; that sentence is the defect in one line')
    want(problems, label, 'Step 4', section, STEP4_BOTH_MODES,
         'does not scope the one-numbered-list rule to both modes; scoped to Mode B '
         'it says nothing about the queue Mode A now builds')
    forbid(problems, label, 'Step 4', section, STEP4_OLD_STOP,
           'still carries the Mode-A-only stop sentence; the new sentence beside the '
           'old one leaves the old one to be found')
    return 1


def check_autonomous(problems, profile):
    label = f'{profile}/fix-feedback'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'fix-feedback', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"What it does NOT relax" line(s)',
                       lines, NOT_RELAX_START, (HEADING,))
    if section is None:
        return 0

    want(problems, label, 'the autonomous gate list', section, NOT_RELAX_EVERY_SOURCE,
         'does not say the gate is every source empty; four places carried the '
         'single-source assumption and this was one of them')
    forbid(problems, label, 'the autonomous gate list', section, NOT_RELAX_OLD,
           'still names "No unresolved threads at all" as the gate, which contradicts '
           "Step 4 one table away")
    return 1


def check_autopilot(problems, profile):
    label = f'{profile}/autopilot'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'autopilot', 'review-loop.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return 0

    section = slice_at(problems, label, '"Unresolved threads exist" branch(es)',
                       lines, BRANCH1_START, (NUMBERED, HEADING))
    if section is None:
        return 0

    want(problems, label, 'Step 6 branch 1', section, BRANCH1_NO_URL,
         'does not name the invocation form with no change-request URL; leaving the '
         'form to inference is what produced both failures')
    want(problems, label, 'Step 6 branch 1', section, BRANCH1_FORM_STATED,
         'does not say why the form is stated rather than inferred, so the next '
         'reader deletes it as redundant')
    want(problems, label, 'Step 6 branch 1', section, BRANCH1_URL_BUYS_NOTHING,
         'does not say the URL buys nothing')
    want(problems, label, 'Step 6 branch 1', section, BRANCH1_RESOLVES_FROM_BRANCH,
         'does not name Step 3b.1 resolving the request from the branch, which is '
         'why the URL buys nothing')
    forbid(problems, label, 'Step 6 branch 1', section, BRANCH1_OLD_MODE_B_CLAIM,
           'still describes the mode it wants instead of the invocation it needs; '
           'that phrasing is the one a run read while passing the URL anyway')
    return 1


CHECKS = (check_modes, check_step3, check_step3b2, check_step4,
          check_autonomous, check_autopilot)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  no profile under profiles/ ships its own .claude/skills/, so every '
              'assertion below would pass vacuously')
        return 1

    problems = []
    checked = 0
    for profile in profiles:
        for check in CHECKS:
            checked += check(problems, profile)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} section(s) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
