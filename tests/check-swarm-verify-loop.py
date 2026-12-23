#!/usr/bin/env python3
"""Drive the swarm verify stages under node and pin the implementer and advisor rules."""

import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILLS = os.path.join('.claude', 'skills')
WORKFLOWS = ('review-code', 'changes-description', 'docs-humanize', 'review-kludge')
ADVISOR = 'Advisor said:'

RULES = """check-swarm-verify-loop.py - the swarm verify stages, driven rather than parsed,
and the prose rules that tier the fix skills' implementer.

what it checks, and what each one is written against:

  review-code verifies ONE PANEL PER FILE, at most PANEL_CAP locations each.
  every workflow agent pays tens of thousands of tokens of injected context
  before it reads a line, so the agent count is the cost. measured on four
  past runs of this repository: 18, 24, 95 and 18 skeptic agents for 5, 4, 2
  and 3 changed files. the driver plants seven locations in one file and one
  in another, and asserts three panels of VOTES skeptics: seven splits six
  and one, and two files never share a panel

  a claim no ballot names is UNVERIFIED, never refuted. a batched skeptic can
  skip a claim, and a skipped claim that read as a refutation would be the
  one silent loss this batching could cause. the driver makes every skeptic
  skip one claim and asserts its location lands in `unverified`

  the fix-list executors are RE-CHECKED, with a bound. changes-description's
  editor:fact-fix and docs-humanize's editor:repair apply an Opus checker's
  literal list on Sonnet, and nothing read the result before it shipped. the
  driver asserts four outcomes per skill: no finding spawns no fix and no
  re-check; a clean re-check stops after one pass; a re-check that never
  clears stops after two passes and returns its items in
  `recheck.outstanding` with `recheck.clean` false; a fix agent that dies
  leaves the original list outstanding and is never reported clean

  every swarm agent names its MODEL and none names an EFFORT. a missing model
  silently inherits CLAUDE_CODE_SUBAGENT_MODEL, and a per-stage effort pin
  multiplies across the 10-25 agents of one run, which the user declined.
  checked over every agent() call the driven runs make, in all four skills

  every delivered swarm prompt carries the `Advisor said:` rule. a workflow
  agent's recorded tool list carries the advisor, so it can call it, and
  only the calling agent can read the reply, while tools/agent-watch looks
  for the restatement in that agent's own transcript

  the implementer spawn in fix-freeform, fix-linear and fix-feedback is
  pinned on effort "xhigh" and carries the `Advisor said:` rule with its
  2-4 line limit and the instruction to carry the line in its report. 11 of
  38 past subagent transcripts that called the advisor restated it, though
  the rule reached them in the injected CLAUDE.md

  fix-freeform and fix-linear plan steps are tagged `mechanical` or
  `judgement` and end on a `Done when:` line, and the executor brief bans
  git writes, code comments and paths outside the brief, and the
  implementer's report lists every path the executor changed, because a run
  stages by name and an unnamed path never reaches the commit. matched per file,
  so a deletion in one skill is not hidden by the other

  the QUESTION ROUND is written once, in spec/questions.md. fix-freeform and
  fix-linear resolve `fix_spec`, point at that file, save the block that
  `render-plan.py --requirements` prints, append it to the description, turn the
  flag on when the answer to the plan approval asks for it, hand the flag to
  autopilot, and move the saved file when an escalation changes the branch.
  autopilot checks for the block before the push by the approved
  plan, puts it back after a regenerated description, and has a row for each
  late --spec value. every place that names the saved file says that `/` in the
  branch is written as `-`. /spec points at the same file and
  writes nothing to Linear before the approval, and then only onto a project or
  an initiative. questions.md is adapted from
  Spec Kit, so it keeps that project's copyright and permission notice

  the roster comes from profile_discovery.discover("skills"). zero
  discovered profiles is an error. a missing artefact is reported against
  its profile, and that scan runs before the node gate, so a box without
  node still names it. without node the driven half is reported as not
  run, never as passed"""

DRIVER = r"""
const fs = require('node:fs')
const plan = JSON.parse(process.argv[2])
const js = fs.readFileSync(plan.artefact, 'utf8')

const desc = () => ({ description: 'a description of the change', throughLine: 'the spine', rationale: 'r', unresolved: [] })
const doc = () => ({ doc: '# The rota\n\nThe ingest service retries a failed batch three times.\n', spine: 's', rationale: 'r', unresolved: [] })
const outline = () => ({ preset: 'runbook', spine: 's', outline: [{ heading: 'The rota', container: 'prose', carries: ['F1'], why: 'w' }], cut: [], rationale: 'r' })
const FACT_ERR = { claim: 'a description of the change', problem: 'wrong', correction: 'right' }
const MISSING = { id: 'F1', text: 'the service retries three times', whyItMatters: 'm' }

const LOCATIONS = [['a.py', 1], ['a.py', 2], ['a.py', 3], ['a.py', 4], ['a.py', 5], ['a.py', 6], ['a.py', 7], ['b.py', 1]]

function responder(skill, scenario) {
  if (skill === 'review-code') {
    let lens = 0
    return (prompt, opts) => {
      if (opts.phase === 'Review') {
        lens += 1
        if (lens > 1) return { findings: [] }
        return { findings: LOCATIONS.map(([file, line]) => ({ file, line, severity: line === 7 ? 'low' : 'high', summary: 's' + file + line, failure_scenario: 'f' })) }
      }
      const numbers = [...prompt.matchAll(/^Claim (\d+) \(/gm)].map((m) => Number(m[1]))
      const named = scenario === 'skip' ? numbers.filter((n) => n !== 1) : numbers
      return { verdicts: named.map((claim) => ({ claim, real: true, reason: 'r' })) }
    }
  }
  if (skill === 'changes-description') {
    let rechecks = 0
    return (prompt, opts) => {
      const label = String(opts.label || '')
      if (label.startsWith('cross:')) return { objections: [], keep: ['k'] }
      if (label.startsWith('judge:')) return { verdict: 'accept', blocking: [] }
      if (label === 'fact-check') return scenario === 'none' ? { accurate: true, errors: [], dropped: [] } : { accurate: false, errors: [FACT_ERR], dropped: [] }
      if (label.startsWith('editor:fact-fix')) return scenario === 'fixfails' ? null : desc()
      if (label.startsWith('fact-recheck')) {
        rechecks += 1
        return scenario === 'dirty' ? { accurate: false, errors: [FACT_ERR], dropped: [] } : { accurate: true, errors: [], dropped: [] }
      }
      return desc()
    }
  }
  if (skill === 'docs-humanize') {
    return (prompt, opts) => {
      const label = String(opts.label || '')
      if (label === 'inventory:ledger') return { items: [{ id: 'F1', text: MISSING.text, kind: 'claim', loadBearing: true }], conflicts: [], purposeRead: 'p' }
      if (label === 'inventory:diagnose') return { provenance: 'generated', density: 'padded', worstFailure: 'padding', evidence: ['a', 'b', 'c'] }
      if (label.startsWith('shape:') || label === 'editor:shape') return outline()
      if (label.startsWith('judge:r')) return { verdict: 'accept', blocking: [] }
      if (label === 'audit:fidelity') return scenario === 'none' ? { missing: [], invented: [], distorted: [], verdict: 'faithful' } : { missing: [MISSING], invented: [], distorted: [], verdict: 'repair' }
      if (label.startsWith('editor:repair')) return scenario === 'fixfails' ? null : doc()
      if (label.startsWith('audit:recheck')) return scenario === 'dirty' ? { missing: [MISSING], invented: [], distorted: [], verdict: 'repair' } : { missing: [], invented: [], distorted: [], verdict: 'faithful' }
      return doc()
    }
  }
  return (prompt, opts) => {
    if (opts.phase === 'Analyze') return { proposals: [] }
    return null
  }
}

const respond = responder(plan.skill, plan.scenario)
const calls = []
const agent = async (prompt, opts) => {
  calls.push({ label: String(opts.label || ''), model: opts.model, effort: opts.effort, advisor: plan.advisor.every((needle) => prompt.includes(needle)), locations: (prompt.match(/^Location: /gm) || []).length, files: [...new Set([...prompt.matchAll(/^Location: (\S+):\d+$/gm)].map((m) => m[1]))] })
  return respond(prompt, opts)
}

const body = new Function(
  'agent', 'parallel', 'phase', 'log', 'args',
  'return (async () => {\n' + js.replace('export const meta =', 'const meta =') + '\n})()'
)

;(async () => {
  const out = await body(agent, (thunks) => Promise.all(thunks.map((f) => f())), () => {}, () => {}, plan.args)
  console.log(JSON.stringify({ calls, out }))
})().catch((err) => {
  console.log(JSON.stringify({ error: String((err && err.stack) || err) }))
})
"""

ARGS = {
    'review-code': {'defaultBranch': 'main', 'files': 'M\ta.py\nM\tb.py', 'diff': 'diff --git a/a.py b/a.py\n+x\n', 'repoRoot': '/planted/root', 'scale': 1},
    'changes-description': {'defaultBranch': 'main', 'files': 'M\ta.py', 'diff': 'diff --git a/a.py b/a.py\n+x\n', 'context': 'the digest', 'rounds': 1, 'oneShot': False},
    'docs-humanize': {'source': '# The rota\n\nThe ingest service retries a failed batch three times before it gives up.\n', 'sourceMeta': {'kind': 'markdown', 'title': 'the rota', 'isOwn': True}, 'purpose': 'an on-call engineer reads this', 'rounds': 1},
    'review-kludge': {'scopeDescription': 'the driver', 'scale': 1, 'areas': [{'name': 'alpha', 'paths': 'alpha.ts', 'summary': 's'}]},
}

LOOPS = {
    'changes-description': ('editor:fact-fix', 'fact-recheck'),
    'docs-humanize': ('editor:repair', 'audit:recheck'),
}

SAVED = '~/.claude/pause-state/<repo>--<%s>.spec.md'
SPEC_RUN = (
    '`fix_ping` and `fix_spec`, lay any flag the user passed over the top',
    '`~/.claude/skills/spec/questions.md`', 'the cap here is 5',
    'render-plan.py <plan>.json --requirements \\\n  > ' + SAVED % 'branch' + '\n',
    '**Then append the requirements block',
    '**An answer that asks to spec it out turns `--spec` on.**',
    '`--ping`, `--spec` — as',
    'mv -f ' + SAVED % 'old branch' + ' \\\n  ' + SAVED % 'new branch' + '\n',
)

PROSE = {
    'fix-freeform/SKILL.md': ('`effort: "xhigh"` and `name: "implementer"`', ADVISOR, '2-4 lines', 'carries each such line verbatim',
                              '`mechanical` or `judgement`', '`Done when:` line', 'forbids touching any other', 'forbids every git write',
                              'restates the no-comments rule', 'never starts a second round', 'every path the executor changed') + SPEC_RUN,
    'fix-linear/SKILL.md': ('`effort: "xhigh"` and `name: "implementer"`', ADVISOR, '2-4 lines', 'carries each such line verbatim',
                            '`mechanical` or `judgement`', '`Done when:` line', 'forbids touching any other', 'forbids every git write',
                            'restates the no-comments rule', 'never starts a second round', 'every path the executor changed',
                            'escalate by Step 2b before the first edit, which also moves the saved `--spec` file') + SPEC_RUN,
    'fix-feedback/SKILL.md': ('`effort: "xhigh"` and `name: "implementer"`', ADVISOR, '2-4 lines', 'carries each such line verbatim'),
    'autopilot/SKILL.md': ('| `--spec true` |', '`fix_spec`',
                           "**The `--spec` row follows the approved plan, not the flag's value now.** A plan approved with `requirements` owes the block",
                           'When the description lacks a block it owes, put it straight after the description text, unchanged, from',
                           '**The requirements block goes too**: put it back straight after the new text'),
    'autopilot/amend.md': ('| `--spec true` | before the plan is approved | Run the question round now',
                           '| `--spec true` | after the plan is approved | Say in one line that it is too late, and change nothing',
                           '| `--spec false` | before the plan is approved | Ask no further question.',
                           '| `--spec false` | after the plan is approved | A no-op.',
                           'then put back the requirements block of a `--spec` run',
                           'and the saved `--spec` file (its "escalating after work has already started" step'),
    'spec/SKILL.md': ('`~/.claude/skills/spec/questions.md`', ADVISOR, '2-4 lines', 'carries each such line verbatim',
                      'writes nothing to Linear before the user approves the draft',
                      '`parent: {type: "Project", id: <uuid>}`', '`parent: {type: "Initiative", id: <uuid>}`',
                      '**The parent is a project or an initiative by default.**'),
    'spec/questions.md': ('Copyright GitHub, Inc.', 'Permission is hereby granted, free of charge',
                          'The above copyright notice and this permission notice shall be included in all'),
}


def node_available():
    try:
        subprocess.run(['node', '--version'], capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def drive(artefact, skill, scenario):
    plan = json.dumps({'artefact': artefact, 'skill': skill, 'scenario': scenario, 'args': ARGS[skill], 'advisor': [ADVISOR, '2-4 lines']})
    with tempfile.NamedTemporaryFile('w', suffix='.cjs', delete=False) as handle:
        handle.write(DRIVER)
        driver = handle.name
    try:
        done = subprocess.run(['node', driver, plan], capture_output=True, text=True)
    finally:
        os.unlink(driver)
    try:
        result = json.loads(done.stdout)
    except ValueError:
        return None, f'{skill}/{scenario}: driver printed unparseable output: {(done.stdout or done.stderr)[:400]!r}'
    if 'error' in result:
        return None, f'{skill}/{scenario}: the driver threw: {result["error"]}'
    return result, None


def check_common(problems, where, calls):
    if not calls:
        problems.append(f'{where}: no agent was spawned, so nothing below was checked')
    for call in calls:
        if not call.get('model'):
            problems.append(f'{where}: agent {call["label"]!r} names no model and inherits the session default')
        if call.get('effort'):
            problems.append(f'{where}: agent {call["label"]!r} pins effort {call["effort"]!r}; swarm agents carry no effort pin')
        if not call.get('advisor'):
            problems.append(f'{where}: agent {call["label"]!r} is not told to restate an advisor call with {ADVISOR!r}')


def check_review_code(problems, where, artefact):
    run, error = drive(artefact, 'review-code', 'all')
    if error:
        problems.append(f'{where}: {error}')
        return
    check_common(problems, where + ' review-code', run['calls'])
    panels = [c for c in run['calls'] if c['label'].startswith('verify:')]
    votes = run['out'].get('votes')
    if len(panels) != 3 * votes:
        problems.append(f'{where} review-code: 8 locations in 2 files spawned {len(panels)} skeptics; '
                        f'one panel per file of at most 6 locations is {3 * votes}')
    for call in panels:
        if len(call['files']) != 1 or call['locations'] > 6:
            problems.append(f'{where} review-code: panel {call["label"]!r} holds {call["locations"]} location(s) '
                            f'across {call["files"]}; a panel holds one file and at most 6 locations')
    if len(run['out'].get('confirmed') or []) != 8 or run['out'].get('unverified'):
        problems.append(f'{where} review-code: every claim was upheld by every ballot, yet '
                        f'{len(run["out"].get("confirmed") or [])} of 8 confirmed and unverified={run["out"].get("unverified")}')
    if any(c['model'] != 'opus' for c in panels if '1' in c['label'].split(':')[-1].split(',')):
        problems.append(f'{where} review-code: a panel holding a high-severity location is not on opus')

    skip, error = drive(artefact, 'review-code', 'skip')
    if error:
        problems.append(f'{where}: {error}')
        return
    unverified = skip['out'].get('unverified') or []
    if len(unverified) != 3 or any(f['file'] + ':' + str(f['line']) in unverified for f in skip['out'].get('confirmed') or []):
        problems.append(f'{where} review-code: the claim each ballot skipped must be UNVERIFIED on its own '
                        f'(3 panels, 3 locations), got unverified={unverified}')


def check_loop(problems, where, artefact, skill):
    fix, recheck = LOOPS[skill]
    expect = {
        'none': ([], 0, True, 0),
        'clean': ([fix, recheck + ':1'], 1, True, 0),
        'dirty': ([fix, recheck + ':1', fix + ':2', recheck + ':2'], 2, False, 1),
        'fixfails': ([fix], 0, False, 1),
    }
    for scenario, (labels, passes, clean, open_items) in expect.items():
        run, error = drive(artefact, skill, scenario)
        if error:
            problems.append(f'{where}: {error}')
            continue
        check_common(problems, f'{where} {skill}/{scenario}', run['calls'])
        seen = [c['label'] for c in run['calls'] if c['label'].startswith((fix, recheck))]
        got = run['out'].get('recheck') or {}
        if seen != labels:
            problems.append(f'{where} {skill}/{scenario}: fix and re-check agents ran as {seen}, expected {labels}')
        if (got.get('passes'), got.get('clean'), len(got.get('outstanding') or [])) != (passes, clean, open_items):
            problems.append(f'{where} {skill}/{scenario}: recheck returned {got}, expected passes={passes} '
                            f'clean={clean} with {open_items} outstanding item(s)')


def check_kludge(problems, where, artefact):
    run, error = drive(artefact, 'review-kludge', 'all')
    if error:
        problems.append(f'{where}: {error}')
        return
    check_common(problems, where + ' review-kludge', run['calls'])


def check_prose(problems, profile):
    for name, needles in PROSE.items():
        path = os.path.join(REPO, 'profiles', profile, SKILLS, name)
        if not os.path.isfile(path):
            problems.append(f'{profile}: no {name} at {path}')
            continue
        text = open(path, encoding='utf-8').read()
        for needle in needles:
            if needle not in text:
                problems.append(f'{profile}: {name} no longer carries {needle!r}')
        named, ruled = text.count('<branch>.spec.md'), text.count('each `/` in the branch')
        if named != ruled:
            problems.append(f'{profile}: {name} names the saved requirements file {named} time(s) and says how to write `/` in the branch {ruled} time(s)')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('skills')
    if not found:
        print(f'0 problem(s): {vacuous("skills")}')
        return 1

    problems = []
    present = []
    for profile in found:
        check_prose(problems, profile)
        for skill in WORKFLOWS:
            artefact = os.path.join(REPO, 'profiles', profile, SKILLS, skill, 'workflow.js')
            if not os.path.isfile(artefact):
                problems.append(f'{profile}: no {skill}/workflow.js at {artefact}')
                continue
            present.append((profile, skill, artefact))

    have_node = node_available()
    if have_node:
        for profile, skill, artefact in present:
            if skill == 'review-code':
                check_review_code(problems, profile, artefact)
            elif skill == 'review-kludge':
                check_kludge(problems, profile, artefact)
            else:
                check_loop(problems, profile, artefact, skill)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    if not have_node:
        print(f'note: node is absent, so {len(present)} workflow(s) were not driven; the prose pins passed')
        return 0

    print(f'ok: verify panels, re-check loops, model pins and the advisor rule hold across '
          f'{len(found)} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
