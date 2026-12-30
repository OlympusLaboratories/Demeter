#!/usr/bin/env python3
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKIP_LABEL = 'ai-review: needs-other-review'

FENCE = re.compile(r'^\s*(?:```|~~~)')
BLANK = re.compile(r'^\s*$')

STEP_5B = re.compile(r'^## Step 5b\b')
STEP_6 = re.compile(r'^## Step 6:')
STEP_7 = re.compile(r'^## Step 7:')
NEXT = re.compile(r'^## Next\s*$')
STEP_2 = re.compile(r'^## Step 2:')
STEP_3 = re.compile(r'^## Step 3:')
STEP_0 = re.compile(r'^## Step 0:')
STEP_1 = re.compile(r'^## Step 1:')

REPLACED = re.compile(r'^\*\*A reviewer that could not see the change is replaced, never re-run\.\*\*')
LEDGER_LINE = re.compile(r'^Record the skip, the swarm that replaced it')
THIRD_CASE = re.compile(r'^- \*\*The review makes no claim about the code\*\*')
GREEN_JOB = re.compile(r'^- \*\*A review job going green is not an approval\.\*\*')
WHICH_COMMIT = re.compile(r"^\*\*What does answer \*on which commit\* is the review job's own conclusion")
REPLIES_ALONE = re.compile(r'^- \*\*Replies alone do not trigger a fresh review\.\*\*')
VERDICT_IS_PASS = re.compile(r'^2\. \*\*The verdict is a pass\*\*')
SCALE_FLAG = re.compile(r"^- `--scale <1\|2\|3>` — force Step 2's scale")

PARAGRAPH_OWES = (
    ('`rerun-check`', re.compile(r'`rerun-check`')),
    ('`rerun-workflow`', re.compile(r'`rerun-workflow`')),
    ('`request-review`', re.compile(r'`request-review`')),
    ('a `review_job` re-run', re.compile(r'never re-run `review_job`')),
    ('one swarm at `--scale 2`', re.compile(r'one `review-code` swarm at `--scale 2`')),
    ('once per change request', re.compile(r'once per change request')),
    ('the Step 5b swarm as the replacement',
     re.compile(r'Launch nothing when Step 5b already launched a swarm')),
    ('an explicit `--review false` declining it',
     re.compile(r'Launch nothing when `--review false` came from the invocation or an amendment')),
    ('Rule 18', re.compile(r'Rule 18')),
    ('the failed review job as no CI failure', re.compile(r'not a CI failure')),
    ('a passed review job as no review', re.compile(r'a pass there is not a review')),
    ('the size-skip label in the status call',
     re.compile(r'`ai-review: needs-other-review` label, and the status call prints it in `labels`')),
    ('the finished review job the label waits for',
     re.compile(r'after the review job finishes on the current head')),
    ('`require_human_approval` unchanged', re.compile(r'`require_human_approval` is unchanged')),
    ('the checklist review item', re.compile(r'run-checklist\.py add <items>\.json review ')),
)
PARAGRAPH_FORBIDS = (
    ('an offer before launching', re.compile(r'offer (?:it|the swarm) (?:first|before)', re.I)),
)

RULES = """check-oversize-review-rule.py -- autopilot replaces a forge reviewer that
declined a change as too large to read, and never re-triggers it, in every
discovered profile.

what it is written against

  the forge's reviewer reads a change under a diff budget. past it, the
  reviewer reports that it did not assess the change. its job used to fail
  there, and Hephaestus now passes it with a label, so a green job is no proof
  of a review. Step 9's third case used to send the run up the whole ladder
  anyway, and every rung bought the same skip again: 9 of 28 skip reviews on
  this repository were repeats on a commit already skipped. the user asked for
  one medium swarm in its place, no further runs, and a merge that does not
  wait on the reviewer.

what each autopilot copy owes

  Steps 6 and 7 are in review-loop.md, Step 5b in swarm.md, Step 8 in apply.md
  and Step 9 in merge.md. each file closes with a "## Next" heading, which is
  the far end of a step's slice.

  Step 6 carries exactly one "A reviewer that could not see the change is
  replaced, never re-run." paragraph, inside Step 6, running to its "Record
  the skip, the swarm that replaced it" line. that slice names rerun-check,
  rerun-workflow, request-review and a review_job re-run as forbidden; one
  review-code swarm at --scale 2, once per change request; a Step 5b swarm as
  the replacement, so a run never gets two; an explicit --review false as a
  decline; Rule 18; the failed job as no CI failure; a passed job as no
  review; the ai-review: needs-other-review label that the status call prints
  in labels, read after the review job finishes on the current head;
  require_human_approval unchanged; and the run-checklist add line for the
  review item. it carries no offer before the launch.

  Step 5b says a size skip adds no second swarm.

  Step 6's "Replies alone" bullet says the review_job re-run stops after a
  size skip.

  Step 7 says a review job that failed on a size skip is not in its table.

  Step 8's condition 2 names the replacing swarm as the review.

  Step 9's third case skips rungs 1 to 3 for a change too large to read and
  points at the Step 6 paragraph.

  Step 9's "going green" bullet and its "on which commit" paragraph both say
  the job can go green on a size skip.

what each github-api.sh copy owes

  pr-status, driven with api_get and graphql_post stubbed to return a change
  request that carries the label, prints that name in labels. the reviewer
  posts its note once, so after a later push the label is the only sign of
  the skip.

what each gitlab-api.sh copy owes

  merge-status, run under bash with a stub curl first on PATH and a planted
  ~/.secrets, prints the same label in labels. the stub answers only for the
  merge request that was asked for. GitLab sends each label as a plain string
  and GitHub sends an object. a profile that ships no gitlab-api.sh owes
  nothing here, and no copy in any profile is an error.

what each review-code copy owes

  Step 0 lists the --scale flag, and Step 2 lets it raise the size table's
  scale and never lower it. so --scale 2 here is the least the swarm runs at.

the slices

  every start anchor must match exactly once outside fenced blocks, and every
  slice needs its far end: an unterminated slice is an error, never a fall
  back to end-of-file. the fence mask applies to both searches. matching runs
  over whitespace-normalised text.

the profile list is derived

  profile_discovery.discover('skills') for the prose and discover('scripts')
  for the status call. zero profiles in either is an error.
"""


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            mask[i] = True
            inside = not inside
            continue
        mask[i] = inside
    return mask


def matches(lines, mask, pattern, start=0):
    return [i for i in range(start, len(lines)) if not mask[i] and pattern.match(lines[i])]


def only(problems, label, lines, mask, pattern, what):
    found = matches(lines, mask, pattern)
    if len(found) != 1:
        problems.append(f'{label}: {len(found)} {what}; expected exactly 1')
        return None
    return found[0]


def span(problems, label, lines, mask, start_re, stop_re, what, inclusive=False):
    start = only(problems, label, lines, mask, start_re, what)
    if start is None:
        return None, None
    stops = matches(lines, mask, stop_re, start + 1)
    if not stops:
        problems.append(f'{label}: {what} has no far end')
        return None, None
    stop = stops[0] + 1 if inclusive else stops[0]
    return start, re.sub(r'\s+', ' ', ' '.join(lines[start:stop]))


def need(problems, label, where, text, what, pattern):
    if text is not None and not pattern.search(text):
        problems.append(f'{label}: {where} does not name {what}')


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def check_autopilot(problems, label, loop, swarm, apply, merge):
    mask = fenced_mask(loop)

    start, paragraph = span(problems, label, loop, mask, REPLACED, LEDGER_LINE,
                            'Step 6 "could not see the change" paragraph(s)', inclusive=True)
    six = only(problems, label, loop, mask, STEP_6, '"## Step 6:" heading(s)')
    seven = only(problems, label, loop, mask, STEP_7, '"## Step 7:" heading(s)')
    if None not in (start, six, seven) and not six < start < seven:
        problems.append(f'{label}: the "could not see the change" paragraph sits outside Step 6')
    for what, pattern in PARAGRAPH_OWES:
        need(problems, label, 'the Step 6 paragraph', paragraph, what, pattern)
    for what, pattern in PARAGRAPH_FORBIDS:
        if paragraph is not None and pattern.search(paragraph):
            problems.append(f'{label}: the Step 6 paragraph carries {what}')

    _, step_5b = span(problems, label, swarm, fenced_mask(swarm), STEP_5B, NEXT, '"## Step 5b" heading(s)')
    need(problems, label, 'Step 5b', step_5b, 'that a size skip adds no second swarm',
         re.compile(r"A size skip from the forge's reviewer adds no second swarm"))

    _, replies = span(problems, label, loop, mask, REPLIES_ALONE, BLANK,
                      '"Replies alone" bullet(s)')
    need(problems, label, 'the "Replies alone" bullet', replies,
         'the size-skip exception to the review_job re-run',
         re.compile(r'except after a size skip'))

    _, step_7 = span(problems, label, loop, mask, STEP_7, NEXT, '"## Step 7:" heading(s)')
    need(problems, label, 'Step 7', step_7, 'the size-skip review job as outside its table',
         re.compile(r'A review job that failed on a size skip is not in this table\.\*\* '
                    r'Step 6 owns it: never retry it'))

    _, condition = span(problems, label, apply, fenced_mask(apply), VERDICT_IS_PASS, BLANK,
                        'Step 8 condition 2 line(s)')
    need(problems, label, 'Step 8 condition 2', condition, 'the replacing swarm as the review',
         re.compile(r'the swarm that replaced it is the review'))

    mask = fenced_mask(merge)
    _, green = span(problems, label, merge, mask, GREEN_JOB, BLANK,
                    'Step 9 "going green" bullet(s)')
    need(problems, label, 'the Step 9 "going green" bullet', green,
         'a declined change as a second reason for a green job',
         re.compile(r'or that it declined a change too large to read'))

    _, commit = span(problems, label, merge, mask, WHICH_COMMIT, BLANK,
                     'Step 9 "on which commit" paragraph(s)')
    need(problems, label, 'the Step 9 "on which commit" paragraph', commit,
         'the size skip as the exception to a green job',
         re.compile(r'A size skip is the exception'))

    _, third = span(problems, label, merge, mask, THIRD_CASE, BLANK,
                    'Step 9 third-case bullet(s)')
    need(problems, label, 'the Step 9 third case', third, 'the skip of rungs 1 to 3',
         re.compile(r'One cause skips rungs 1 to 3: a change too large for the reviewer to read'))
    need(problems, label, 'the Step 9 third case', third, 'the Step 6 paragraph',
         re.compile(r'\*A reviewer that could not see the change\* governs it'))


def check_review_code(problems, label, lines):
    mask = fenced_mask(lines)
    flag = only(problems, label, lines, mask, SCALE_FLAG, '--scale flag line(s) outside fences')
    zero = only(problems, label, lines, mask, STEP_0, '"## Step 0:" heading(s)')
    one = only(problems, label, lines, mask, STEP_1, '"## Step 1:" heading(s)')
    if None not in (flag, zero, one) and not zero < flag < one:
        problems.append(f'{label}: the --scale flag is listed outside Step 0')
    _, step_2 = span(problems, label, lines, mask, STEP_2, STEP_3, '"## Step 2:" heading(s)')
    need(problems, label, 'Step 2', step_2, '--scale raising the size table and never lowering it',
         re.compile(r'A `--scale` from Step 0 can raise the scale and never lower it'))


def check_adapter(problems, profile):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'github-api.sh')
    if not os.path.isfile(path):
        problems.append(f'{profile}: no github-api.sh, which prints the size-skip label')
        return
    loader = importlib.machinery.SourceFileLoader('adapter_labels', path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader('adapter_labels', loader))
    loader.exec_module(module)
    printed = []
    module.emit = printed.append
    module.api_get = lambda *_: {'state': 'closed', 'labels': [{'name': SKIP_LABEL}]}
    module.graphql_post = lambda *_: {'repository': {'pullRequest': {'reviewDecision': None}}}
    module.cmd_pr_status(None, ['owner', 'repo', '1'])
    if printed[0].get('labels') != [SKIP_LABEL]:
        problems.append(f'{profile}: pr-status prints labels={printed[0].get("labels")!r} '
                        f'for a change request labelled {SKIP_LABEL!r}')


def check_gitlab_adapter(problems, profile, path):
    with tempfile.TemporaryDirectory() as scratch:
        with open(os.path.join(scratch, '.secrets'), 'w') as handle:
            handle.write('export GITLAB_PERSONAL_ACCESS_TOKEN="stub-token"\n')
        stub = os.path.join(scratch, 'curl')
        with open(stub, 'w') as handle:
            handle.write('#!/bin/sh\nfor arg; do\n  case "$arg" in\n    */merge_requests/7) printf %s \''
                         + json.dumps({'labels': [SKIP_LABEL]}) + "'; exit 0 ;;\n  esac\ndone\nexit 22\n")
        os.chmod(stub, 0o755)
        environment = {**os.environ, 'HOME': scratch,
                       'PATH': scratch + os.pathsep + os.environ.get('PATH', '')}
        done = subprocess.run(['bash', path, 'merge-status', 'g%2Fp', '7'], env=environment,
                              capture_output=True, text=True, timeout=60)
    if done.returncode:
        problems.append(f'{profile}: merge-status exited {done.returncode}: '
                        f'{done.stderr.strip()[:160]}')
        return
    labels = json.loads(done.stdout).get('labels')
    if labels != [SKIP_LABEL]:
        problems.append(f'{profile}: merge-status prints labels={labels!r} '
                        f'for a change request labelled {SKIP_LABEL!r}')


SOURCES = (
    ('autopilot', ('review-loop.md', 'swarm.md', 'apply.md', 'merge.md'), check_autopilot),
    ('review-code', ('SKILL.md',), check_review_code),
)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills')
    adapters = discover('scripts')
    if not profiles or not adapters:
        print('1 problem(s):')
        print('  %s' % vacuous('scripts' if profiles else 'skills'))
        return 1

    problems = []
    for profile in adapters:
        check_adapter(problems, profile)
    gitlab = [(profile, path) for profile in adapters
              for path in [os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'gitlab-api.sh')]
              if os.path.isfile(path)]
    if not gitlab:
        problems.append('no profile ships gitlab-api.sh, so merge-status was never run')
    for profile, path in gitlab:
        check_gitlab_adapter(problems, profile, path)
    for profile in profiles:
        for skill, names, check in SOURCES:
            label = f'{profile}/{skill}'
            folder = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
            absent = [name for name in names if not os.path.isfile(os.path.join(folder, name))]
            if absent:
                problems.append(f'{label}: no {", ".join(absent)} in {folder}')
                continue
            check(problems, label, *(read(os.path.join(folder, name)) for name in names))

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: the oversize-review rule holds in autopilot and review-code across '
          f'{len(profiles)} discovered profile(s): {", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
