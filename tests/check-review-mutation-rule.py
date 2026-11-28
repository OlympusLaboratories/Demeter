#!/usr/bin/env python3
"""Drive review-code's two swarm prompts under node and assert each forbids in-place mutation."""

import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SCRIPT = os.path.join('.claude', 'skills', 'review-code', 'workflow.js')
SENTINEL = '/fixture/repo-root-SENTINEL'

RULES = """check-review-mutation-rule.py - the write prohibition in review-code's swarm prompts.

what it checks, and what each one is written against:

  the prompts are read from the script AS DELIVERED - workflow.js is executed
  under node with agent/parallel/log/args stubbed and every prompt string
  captured - rather than grepped out of the source. the rule names ${repoRoot},
  and a grep over the source cannot tell an interpolated root from the literal
  two-dollar token: "${repoRoot}" in the file is not a rule any agent reads.
  the pinned form carries a sentinel root, so a match proves interpolation

  BOTH stages carry it, asserted separately. this is the defect itself, not a
  precaution: the review-lens prompt and the skeptic-panel prompt were two
  independent strings, a verifier agent proved a test-coverage finding by
  deleting a line in the live worktree under review and never restoring it, and
  its siblings on the same panel ran the identical mutation correctly in a
  scratch copy. one prompt carrying guidance the other lacks is the shape that
  produced it, so a check that pooled the two would pass on exactly that

  a stage that spawned NO agent is a failure, not a pass. the fixture has to
  reach the skeptic panel for the verify assertions to mean anything - it
  returns one in-scope finding so a cluster survives to be verified - and a
  fixture that stopped reaching it would leave every verify assertion passing
  vacuously, which is the same vacuity the zero-profiles guard below is for

  three properties are pinned per prompt, and the prohibition is the half that
  matters. "mutation is encouraged" alone is what the agents already inferred
  for themselves. so: mutation never happens IN PLACE, nothing is created,
  edited or deleted under the interpolated root, and a scratch directory is
  named as the route - a prohibition that leaves no route is what they
  improvised around in the first place

  nothing here is compared across profiles. profiles/check-transform.py already
  compares every tracked file under a profile, so the three copies are
  drift-checked by it - but it compares each copy against its COUNTERPART, so a
  clause deleted identically from all three is not drift and passes it. that is
  the hole this file exists in, and the same one check-swarm-opt-in-rule.py was
  written against

  the roster comes from profile_discovery.discover("skills"), the one owner of
  which profiles are real. this file carried its own copy of the guards and
  that copy was missing the .claude guard between the profile directory and
  skills/ - os.path.isdir resolves through a symlink, so a profile laid out as
  a real directory holding one .claude symlink counted as owning a real copy
  and was asserted about twice under two names. a second copy of the guards
  held together by prose is a copy that drifts, which this repo measured once
  already on check-publish-artifact.sh. zero discovered profiles is an error,
  that being the one state in which every assertion passes vacuously

  the capability is skills rather than this file's own workflow.js, because
  keying discovery on the asserted artefact turns a missing one into a silent
  skip - the roster defect arriving by the back door. a discovered profile that
  ships no workflow.js is reported against that profile and the rest carry on

  that scan runs BEFORE the node gate, and the ordering is the assertion. it is
  pure filesystem work and needs no node, and the first draft put it after the
  gate - so on a box without node a profile whose workflow.js was deleted
  printed `note: node is absent` and exited 0, never naming the missing file.
  caught in review. the gate now only skips the driving, a problem found before
  it still exits 1, and the note counts the profiles that were going to be
  driven rather than every profile discovered

  the driving is skipped when node is absent, which is reported rather than
  passed over in silence."""

PINS = (
    (
        'the in-place prohibition',
        re.compile(r'never\s+happens\s+in\s+place', re.I),
        'an agent asked to prove a coverage claim cannot do it by reading, so it mutates; '
        'the prompt has to say where',
    ),
    (
        'the write prohibition, anchored to the interpolated repo root',
        re.compile(r'NOTHING\s+under\s+' + re.escape(SENTINEL)),
        'the rule must name the tree under review and must arrive interpolated',
    ),
    (
        'the scratch directory as the sanctioned route',
        re.compile(r'scratch\s+directory', re.I),
        'a prohibition leaving no route is what was improvised around',
    ),
)

DRIVER = r"""
const fs = require('node:fs')
const js = fs.readFileSync(process.argv[2], 'utf8')
const ROOT = process.argv[3]

const args = {
  defaultBranch: 'main',
  repoRoot: ROOT,
  files: 'M\tsrc/thing.py',
  diff: 'diff --git a/src/thing.py b/src/thing.py\n@@ -1,1 +1,1 @@\n-old\n+new\n',
  scale: 1,
}

const prompts = []
let reviews = 0
const agent = async (prompt, opts) => {
  prompts.push({ prompt, label: opts.label, phase: opts.phase })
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

const body = new Function(
  'agent', 'parallel', 'log', 'args',
  'return (async () => {\n' + js.replace('export const meta =', 'const meta =') + '\n})()'
)

;(async () => {
  const out = await body(
    agent,
    (thunks) => Promise.all(thunks.map((f) => f())),
    () => {},
    args
  )
  console.log(JSON.stringify({ prompts, votes: out.votes, dimensions: out.dimensions }))
})().catch((err) => {
  console.log(JSON.stringify({ error: String((err && err.stack) || err) }))
})
"""


def fail(problems, message):
    problems.append(message)


def node_available():
    try:
        subprocess.run(['node', '--version'], capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def drive(script_path):
    with tempfile.NamedTemporaryFile('w', suffix='.cjs', delete=False) as handle:
        handle.write(DRIVER)
        driver = handle.name
    try:
        done = subprocess.run(
            ['node', driver, script_path, SENTINEL], capture_output=True, text=True)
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


def assert_prompts(problems, profile, payload):
    for phase, what in (('Review', 'review-lens'), ('Verify', 'skeptic-panel')):
        got = [p for p in payload['prompts'] if p.get('phase') == phase]
        if not got:
            fail(problems, f'{profile}: no {phase}-phase agent was spawned, so every '
                           f'{what} assertion would pass vacuously')
            continue
        for prompt in got:
            text = prompt.get('prompt') or ''
            for name, pattern, why in PINS:
                if not pattern.search(text):
                    fail(problems, f'{profile}: the {what} prompt '
                                   f'({prompt.get("label")}) is missing {name} - {why}')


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
        script = os.path.join(REPO, 'profiles', profile, SCRIPT)
        if not os.path.isfile(script):
            fail(problems, f'{profile}: no review-code/workflow.js at {script}, but '
                           f'the profile ships its own .claude/skills')
            continue
        present.append((profile, script))

    have_node = node_available()
    driven = 0
    if have_node:
        for profile, script in present:
            payload, error = drive(script)
            if error:
                fail(problems, f'{profile}: {error}')
                continue
            driven += 1
            assert_prompts(problems, profile, payload)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    if not have_node:
        print(f'note: node is absent, so the {len(present)} profile(s) were not driven')
        return 0

    print(f'ok: both review-code swarm prompts forbid in-place mutation across '
          f'{driven} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
