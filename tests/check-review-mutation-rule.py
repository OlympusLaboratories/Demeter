#!/usr/bin/env python3
"""Drive every swarm skill's agent prompts under node and assert each forbids writing to the tree under review."""

import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SENTINEL = '/fixture/repo-root-SENTINEL'

RULES = """check-review-mutation-rule.py - the write prohibition in every swarm skill's agent prompts.

what it checks, and what each one is written against:

  the prompts are read AS DELIVERED - each skill's script is executed under node
  with agent/parallel/log/args stubbed and every prompt string captured - rather
  than grepped out of the source. the rule names the repository root, and a grep
  over the source cannot tell an interpolated root from the literal two-dollar
  token: "${repoRoot}" in the file is not a rule any agent reads. the pinned
  form carries a sentinel root, so a match proves interpolation

  EVERY STAGE CARRIES IT, ASSERTED SEPARATELY. this is the defect itself, not a
  precaution: review-code's review-lens prompt and skeptic-panel prompt were two
  independent strings, a verifier agent proved a test-coverage finding by
  deleting a line in the live worktree under review and never restoring it, and
  its siblings on the same panel ran the identical mutation correctly in a
  scratch copy. one prompt carrying guidance the other lacks is the shape that
  produced it, so a check that pooled a skill's stages would pass on exactly
  that. changes-description has six stages and eight prompts, and one of them -
  the fact-checker - carried no rules block of any kind before this file covered
  it, which is the same hole one skill over

  a stage that spawned NO agent is a failure, not a pass. each skill's fixture
  has to reach its last stage for the assertions there to mean anything, and a
  fixture that stopped reaching one would leave every assertion on it passing
  vacuously - the same vacuity the zero-profiles guard below is for. the
  fixtures are built to get there rather than to be realistic: review-code's
  returns one in-scope finding so a cluster survives to be verified,
  changes-description's judges return "revise" with a blocking objection and its
  fact-checker reports an error, which is the only way the debate rounds and the
  fact-fix editor are reached at all

  THE UNIT IS THE LABEL, NOT THE PHASE, AND THAT IS NOT A TIDY-UP. a per-phase
  guard was the first draft and it cannot see what this file is for:
  changes-description's `judge:` and `editor:r` prompts share the Debate phase,
  and its `fact-check` and `editor:fact-fix` prompts share Fact-check, so either
  one could stop being spawned with its sibling keeping that phase non-empty and
  every assertion on the missing prompt passing. eight prompts over six phases
  means a phase roster is two prompts short of the thing being asserted

  and EVERY DELIVERED PROMPT MUST BE CLAIMED BY EXACTLY ONE DECLARED STAGE.
  claimed by NONE is the other direction of the same hole: a skill that grows a
  ninth prompt with no entry here would be driven, would deliver it, and nothing
  would check it - the hand-maintained-roster failure this repo keeps
  rediscovering. claimed by SEVERAL is the prefix collision, and the exactly-one
  form is why the match can stay a plain startswith. a declared prefix that is
  also a prefix of another stage's labels would otherwise have its vacuity guard
  satisfied by that other stage's prompts - collapse the three editor stages
  into one `editor:` entry and `editor:fact-fix` could stop being spawned with
  nothing saying so, which is exactly the defect the label unit replaced the
  phase unit to fix. no collision exists today; this makes one a failure that
  names both stages rather than a hazard that depends on the roster staying
  careful. NOTE the harm is the vacuity guard and not a mis-assertion: every
  stage is checked against the same pins, so a prompt matched to the wrong stage
  is asserted against identical properties and loses nothing

  DOCS-HUMANIZE DECLARES `editor:r1` RATHER THAN `editor:r`, AND THAT IS THE
  EXACTLY-ONE RULE ABOVE BITING FOR REAL. its round editor is labelled
  `editor:r${round}` and its repair editor `editor:repair`, so an `editor:r`
  prefix claims both and one stage's vacuity guard is satisfied by the other's
  prompt - the collision the paragraph above says does not exist today. the
  fixture passes `rounds: 1`, which reaches the round editor exactly once
  (ROUNDS === 1 makes the `finalRound && ROUNDS > 1` break false), so `editor:r1`
  is both disjoint from `editor:repair` and the label actually delivered. a
  fixture later driving two rounds would deliver `editor:r2` claimed by nothing
  and fail loudly, which is the right direction. renaming the skill's own
  `editor:repair` was the alternative and was rejected: it changes a shipped
  journal label to suit a test, and the roster is this file's to choose where the
  script's labels are not

  three properties are pinned per prompt, and the prohibition is the half that
  matters. "mutation is encouraged" alone is what review-code's agents already
  inferred for themselves. so: mutation never happens IN PLACE, nothing is
  created, edited or deleted under the named root, and a scratch directory is
  named as the route - a prohibition that leaves no route is what they
  improvised around in the first place

  THE ROOTLESS RUN IS THE SECOND HALF, AND IT IS NOT A DUPLICATE. repoRoot is
  REQUIRED in review-code - its own validation loop throws without one - and
  OPTIONAL in changes-description, review-kludge and docs-humanize, whose scope
  clause degrades to an empty string or to a tree named in words when it is
  absent. docs-humanize is the one where that is the ordinary case rather than a
  degraded one: its target is as often a Notion page or a ticket as a file, so
  there is frequently no checkout to name at all. so a clause anchored on the root alone
  would vanish on exactly the run that omits it, while a checker driving only
  WITH a root would still pass. those two skills are therefore driven twice, and
  the second run pins that the prohibition survives with a tree named in words
  instead of by path. that pin carries a negative lookahead on "undefined",
  because a regression making the path unconditional renders the sentence as
  "NOTHING under undefined" - which reads as a prohibition to a pattern looking
  only for a non-space character, and as nothing at all to an agent

  the carrier differs per skill and the driver branches on the extension.
  review-code and changes-description ship an extracted workflow.js;
  review-kludge's and docs-humanize's scripts are inline in SKILL.md and are the
  two entries in check-workflow-scripts.py's INLINE_ONLY, so each is extracted by
  its OWN backtick count on check-kludge-synthesis.py's precedent, which fails
  loudly on a missing or unclosed fence rather than parsing an empty string. both
  fence with FOUR backticks today, so nothing yet depends on the count being read
  per carrier - it is read that way so that neither file's fence is pinned by this
  driver, a skill legitimately changing its own count being an editing decision
  rather than a regression

  review-kludge GAINED a repoRoot arg so its clause could name a tree. it passed
  scopeDescription and per-area path strings and nothing else, both free text the
  caller composes, so there was no path to interpolate. the arg is read in Step
  3 with a bare `git rev-parse --show-toplevel`, which captures nothing into a
  shell variable and sits outside the Step 1 slice
  check-review-kludge-git-shape.py bounds - that checker is run alongside this
  one for exactly that reason

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile, so the copies are drift-checked by
  it - but it compares each copy against its COUNTERPART, so a clause deleted
  identically from all of them is not drift and passes it. that is the hole this
  file exists in, and the same one check-swarm-opt-in-rule.py was written
  against

  the roster comes from profile_discovery.discover("skills"), the one owner of
  which profiles are real. zero discovered profiles is an error, that being the
  one state in which every assertion passes vacuously

  the capability is skills rather than any one of these artefacts, because
  keying discovery on the asserted file turns a missing one into a silent skip -
  the roster defect arriving by the back door. a discovered profile missing one
  carrier is reported against that profile and the rest carry on

  that scan runs BEFORE the node gate, and the ordering is the assertion. it is
  pure filesystem work and needs no node, and an earlier draft put it after the
  gate - so on a box without node a profile whose carrier was deleted printed
  `note: node is absent` and exited 0, never naming the missing file. the gate
  now only skips the driving, a problem found before it still exits 1, and the
  note counts the runs that were going to be driven rather than every profile
  discovered

  the driving is skipped when node is absent, which is reported rather than
  passed over in silence."""

IN_PLACE = (
    'the in-place prohibition',
    re.compile(r'never\s+happens\s+in\s+place', re.I),
    'an agent asked to prove a claim it cannot prove by reading will mutate, so '
    'the prompt has to say where',
)
ROOTED = (
    'the write prohibition, anchored to the interpolated repo root',
    re.compile(r'NOTHING\s+under\s+' + re.escape(SENTINEL)),
    'the rule must name the tree under review and must arrive interpolated',
)
NAMED = (
    'the write prohibition, still naming a tree with no root passed',
    re.compile(r'delete\s+NOTHING\s+under\s+(?!undefined\b)\S'),
    'repoRoot is optional in this skill, so a clause that exists only when it is '
    'passed is absent on exactly the run that omits it - and an unconditional '
    'path renders as "under undefined", which prohibits nothing',
)
SCRATCH = (
    'the scratch directory as the sanctioned route',
    re.compile(r'scratch\s+directory', re.I),
    'a prohibition leaving no route is what was improvised around',
)

ROOTED_PINS = (IN_PLACE, ROOTED, SCRATCH)
ROOTLESS_PINS = (IN_PLACE, NAMED, SCRATCH)

DIFF = 'diff --git a/src/thing.py b/src/thing.py\n@@ -1,1 +1,1 @@\n-old\n+new\n'
FILES = 'M\tsrc/thing.py'

SOURCE = ('# The rota\n\nThe ingest service retries a failed batch three times before it '
          'gives up and writes the batch to the dead-letter table. Nobody is named as the '
          'owner of the overnight rota, and the date it was last reviewed is not recorded '
          'anywhere in this document.\n')

SKILLS = (
    {
        'skill': 'review-code',
        'artefact': os.path.join('.claude', 'skills', 'review-code', 'workflow.js'),
        'stages': (('review:', 'review-lens'), ('verify:', 'skeptic-panel')),
        'args': {'defaultBranch': 'main', 'files': FILES, 'diff': DIFF, 'scale': 1},
        'rootless': False,
    },
    {
        'skill': 'changes-description',
        'artefact': os.path.join('.claude', 'skills', 'changes-description', 'workflow.js'),
        'stages': (
            ('draft:', 'drafter'),
            ('cross:', 'cross-examiner'),
            ('editor:synthesize', 'synthesising editor'),
            ('judge:', 'debate judge'),
            ('editor:r', 'revising editor'),
            ('compose:', 'composing editor'),
            ('fact-check', 'fact-checker'),
            ('editor:fact-fix', 'fact-fix editor'),
        ),
        'args': {
            'defaultBranch': 'main',
            'files': FILES,
            'diff': DIFF,
            'context': 'the author renamed a branch and the digest says why',
            'rounds': 2,
            'oneShot': False,
        },
        'rootless': True,
    },
    {
        'skill': 'review-kludge',
        'artefact': os.path.join('.claude', 'skills', 'review-kludge', 'SKILL.md'),
        'stages': (
            ('analyze:', 'area analyst'),
            ('synthesize-patterns', 'pattern synthesizer'),
            ('critique:', 'critique panel'),
        ),
        'args': {
            'scopeDescription': 'the driver',
            'scale': 1,
            'areas': [
                {'name': 'alpha', 'paths': 'alpha.ts', 'summary': 's'},
                {'name': 'beta', 'paths': 'beta.ts', 'summary': 's'},
            ],
        },
        'rootless': True,
    },
    {
        'skill': 'docs-humanize',
        'artefact': os.path.join('.claude', 'skills', 'docs-humanize', 'SKILL.md'),
        'stages': (
            ('inventory:ledger', 'fact-ledger archivist'),
            ('inventory:diagnose', 'document diagnostician'),
            ('shape:', 'shape persona'),
            ('editor:shape', 'structural editor'),
            ('compose', 'composing editor'),
            ('judge:r', 'judge persona'),
            ('editor:r1', 'round editor'),
            ('audit:fidelity', 'fidelity auditor'),
            ('editor:repair', 'repair editor'),
        ),
        'args': {
            'source': SOURCE,
            'sourceMeta': {'kind': 'markdown', 'title': 'the rota', 'isOwn': True},
            'purpose': 'an on-call engineer reads this to find out who to wake',
            'rounds': 1,
        },
        'rootless': True,
    },
)

DRIVER = r"""
const fs = require('node:fs')
const plan = JSON.parse(process.argv[2])

const out = (payload) => { console.log(JSON.stringify(payload)); process.exit(0) }

const src = fs.readFileSync(plan.artefact, 'utf8')
let js = src
if (plan.artefact.endsWith('.md')) {
  const open = src.match(/^(`{3,})js$/m)
  if (!open) out({ error: 'no js fence in the markdown carrier' })
  const ticks = open[1]
  const from = src.indexOf('\n', open.index) + 1
  const to = src.indexOf('\n' + ticks + '\n', from)
  if (to < 0) out({ error: 'unclosed js fence in the markdown carrier' })
  js = src.slice(from, to)
}

const desc = () => ({
  description: 'a description of the change',
  throughLine: 'the spine',
  rationale: 'because the persona forced it',
  unresolved: [],
})

const proposal = (area, n) => ({
  title: area + ' proposal ' + n,
  area: area,
  category: 'duplication',
  locations: [area + '.ts:' + n],
  problem: 'p',
  ideal_pattern: 'ip',
  refactor: 'r',
  impact: 'high',
  risk: 'low',
  effort: 'small',
})

const STUBS = {
  'review-code': () => {
    let reviews = 0
    return (prompt, opts) => {
      if (opts.phase !== 'Review') return { verdicts: [{ claim: 1, real: false, reason: 'r' }] }
      reviews += 1
      if (reviews > 1) return { findings: [] }
      return {
        findings: [{
          file: 'src/thing.py',
          line: 7,
          severity: 'high',
          category: 'tests',
          summary: 'the new branch has no test',
          failure_scenario: 'input x reaches the branch and nothing asserts the result',
        }],
      }
    }
  },
  'changes-description': () => (prompt, opts) => {
    const label = String(opts.label || '')
    if (label.startsWith('draft:')) return desc()
    if (label.startsWith('cross:')) return { objections: [], keep: ['the spine'] }
    if (label === 'editor:synthesize') return desc()
    if (label.startsWith('judge:')) {
      return {
        verdict: 'revise',
        blocking: [{ quote: 'a description of the change', problem: 'it names no module', fix: 'name it' }],
      }
    }
    if (label.startsWith('editor:r')) return desc()
    if (label.startsWith('compose:')) return desc()
    if (label === 'fact-check') {
      return {
        accurate: false,
        errors: [{ claim: 'a description of the change', problem: 'the diff says otherwise', correction: 'say what it says' }],
        dropped: [],
      }
    }
    if (label === 'editor:fact-fix') return desc()
    return null
  },
  'docs-humanize': () => {
    const doc = () => ({
      doc: '# The rota\n\nThe ingest service retries a failed batch three times, then writes it to the dead-letter table.\n\n## Nobody has decided\n\n- No owner is named for the overnight rota.\n',
      spine: 'who to wake when a batch dies',
      rationale: 'cut the benefit sentences',
      unresolved: [],
    })
    const outline = () => ({
      preset: 'runbook',
      spine: 'who to wake when a batch dies',
      outline: [{ heading: 'The rota', container: 'prose', carries: ['F1'], why: 'the reader starts here' },
                { heading: 'Nobody has decided', container: 'bullets', carries: ['F2'], why: 'the gap is the point' }],
      cut: [],
      rationale: 'chose the doer over the skimmer',
    })
    return (prompt, opts) => {
      const label = String(opts.label || '')
      if (label === 'inventory:ledger') {
        return {
          items: [
            { id: 'F1', text: 'the ingest service retries a failed batch three times', kind: 'claim', loadBearing: true },
            { id: 'F2', text: 'no owner is named for the overnight rota', kind: 'open-question', loadBearing: true },
          ],
          conflicts: [],
          purposeRead: 'it tells an on-call engineer what to do when a batch dies',
        }
      }
      if (label === 'inventory:diagnose') {
        return {
          provenance: 'generated',
          density: 'padded',
          worstFailure: 'padding',
          evidence: ['every bullet is shaped the same way', 'the closing restates the opening', 'no number appears twice'],
        }
      }
      if (label.startsWith('shape:') || label === 'editor:shape') return outline()
      if (label === 'compose') return doc()
      if (label.startsWith('judge:r')) {
        return {
          verdict: 'revise',
          blocking: [{ quote: 'The ingest service retries a failed batch three times', problem: 'it does not say what happens next', fix: 'name the dead-letter table' }],
        }
      }
      if (label.startsWith('editor:r1')) return doc()
      if (label === 'audit:fidelity') {
        return {
          missing: [{ id: 'F2', text: 'no owner is named for the overnight rota', whyItMatters: 'the reader cannot escalate' }],
          invented: [],
          distorted: [],
          verdict: 'repair',
        }
      }
      if (label === 'editor:repair') return doc()
      return null
    }
  },
  'review-kludge': () => (prompt, opts) => {
    if (opts.phase === 'Analyze') {
      const area = String(opts.label || '').split(':')[1]
      return { proposals: [proposal(area, 1), proposal(area, 2)] }
    }
    if (opts.phase === 'Patterns') {
      return {
        patterns: [{ name: 'p1', description: 'd', where_diverges: 'w' }],
        consolidated: [{ ref_ids: ['R001', 'R003'] }, { ref_ids: ['R002'] }, { ref_ids: ['R004'] }],
      }
    }
    const ids = [...prompt.matchAll(/^(P\d\d) — /gm)].map((m) => m[1])
    return { votes: ids.map((id) => ({ id, keep: true, reason: 'ok' })) }
  },
}

const make = STUBS[plan.skill]
if (!make) out({ error: 'the driver carries no stub for ' + plan.skill })
const respond = make()

const prompts = []
const agent = async (prompt, opts) => {
  prompts.push({ prompt: prompt, label: opts.label, phase: opts.phase })
  return respond(prompt, opts)
}

const body = new Function(
  'agent', 'parallel', 'phase', 'log', 'args',
  'return (async () => {\n' + js.replace('export const meta =', 'const meta =') + '\n})()'
)

;(async () => {
  await body(
    agent,
    (thunks) => Promise.all(thunks.map((f) => f())),
    () => {},
    () => {},
    plan.args
  )
  console.log(JSON.stringify({ prompts }))
})().catch((err) => {
  console.log(JSON.stringify({ error: String((err && err.stack) || err) }))
})
"""


def fail(problems, message):
    problems.append(message)


def node_available():
    try:
        done = subprocess.run(['node', '--version'], capture_output=True, text=True)
    except OSError:
        return False
    return done.returncode == 0


def drive(skill, artefact, args):
    plan = json.dumps({'skill': skill, 'artefact': artefact, 'args': args})
    with tempfile.NamedTemporaryFile('w', suffix='.cjs', delete=False) as handle:
        handle.write(DRIVER)
        driver = handle.name
    try:
        done = subprocess.run(['node', driver, plan], capture_output=True, text=True)
    finally:
        os.unlink(driver)
    if done.returncode != 0:
        return None, done.stderr.strip() or 'node exited non-zero with no stderr'
    try:
        payload = json.loads(done.stdout)
    except ValueError:
        return None, f'driver printed unparseable output: {done.stdout[:400]!r}'
    if payload.get('error'):
        return None, f'the script threw under the driver: {payload["error"][:400]}'
    return payload, None


def assert_prompts(problems, profile, spec, run, pins, payload):
    where = f'{profile}/{spec["skill"]} ({run})'
    owners = {}
    for label, what in spec['stages']:
        got = [p for p in payload['prompts']
               if str(p.get('label') or '').startswith(label)]
        if not got:
            fail(problems, f'{where}: no {label!r} agent was spawned, so every '
                           f'{what} assertion would pass vacuously')
            continue
        for prompt in got:
            owners.setdefault(prompt.get('label'), set()).add(label)
            text = prompt.get('prompt') or ''
            for name, pattern, why in pins:
                if not pattern.search(text):
                    fail(problems, f'{where}: the {what} prompt '
                                   f'({prompt.get("label")}) is missing {name} - {why}')

    for prompt in payload['prompts']:
        label = prompt.get('label')
        claims = sorted(owners.get(label) or ())
        if not claims:
            fail(problems, f'{where}: the prompt labelled {label!r} is claimed by no '
                           f'declared stage, so nothing asserted anything about it - '
                           f'add it to this skill\'s stages')
        elif len(claims) > 1:
            named = ', '.join(repr(c) for c in claims)
            fail(problems, f'{where}: the prompt labelled {label!r} is claimed by '
                           f'{len(claims)} declared stages ({named}), so one stage\'s '
                           f'vacuity guard can be satisfied by another stage\'s prompt - '
                           f'make the prefixes disjoint')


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
        for spec in SKILLS:
            artefact = os.path.join(REPO, 'profiles', profile, spec['artefact'])
            if not os.path.isfile(artefact):
                fail(problems, f'{profile}: no {spec["skill"]} prompt carrier at '
                               f'{artefact}, but the profile ships its own .claude/skills')
                continue
            present.append((profile, spec, artefact))

    runs = sum(2 if spec['rootless'] else 1 for _profile, spec, _path in present)
    have_node = node_available()
    driven = 0
    if have_node:
        for profile, spec, artefact in present:
            modes = [('with the root interpolated', True)]
            if spec['rootless']:
                modes.append(('with no root passed', False))
            for run, rooted in modes:
                args = dict(spec['args'])
                if rooted:
                    args['repoRoot'] = SENTINEL
                payload, error = drive(spec['skill'], artefact, args)
                if error:
                    fail(problems, f'{profile}/{spec["skill"]} ({run}): {error}')
                    continue
                driven += 1
                pins = ROOTED_PINS if rooted else ROOTLESS_PINS
                assert_prompts(problems, profile, spec, run, pins, payload)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    if not have_node:
        print(f'note: node is absent, so the {runs} run(s) were not driven')
        return 0

    print(f'ok: the write prohibition reaches every agent prompt in {len(SKILLS)} swarm '
          f'skill(s) over {driven} driven run(s) across {len(found)} discovered '
          f'profile(s): {", ".join(found)}')
    return 0


sys.exit(main())
