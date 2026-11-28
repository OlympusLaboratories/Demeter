#!/usr/bin/env python3
"""Drive review-code's two swarm prompts under node and assert each forbids in-place mutation."""

import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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

  profiles are DISCOVERED from capability - a real directory under profiles/
  carrying that workflow.js, with a symlinked skills/ excluded - so the Pi
  profile excludes itself without a denylist. zero discovered profiles is an
  error, that being the one state in which every assertion passes vacuously

  skipped when node is absent, which is reported rather than passed over in
  silence."""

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


def profiles():
    root = os.path.join(REPO, 'profiles')
    found = []
    for name in sorted(os.listdir(root)):
        where = os.path.join(root, name)
        if os.path.islink(where) or not os.path.isdir(where):
            continue
        if os.path.islink(os.path.join(where, '.claude', 'skills')):
            continue
        if os.path.isfile(os.path.join(where, SCRIPT)):
            found.append(name)
    return found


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

    found = profiles()
    if not found:
        print('0 problem(s): no profile carries review-code/workflow.js - discovery is '
              'broken, since every assertion would pass vacuously')
        return 1

    if not node_available():
        print(f'note: node is absent, so the {len(found)} profile(s) were not driven')
        return 0

    problems = []
    for profile in found:
        payload, error = drive(os.path.join(REPO, 'profiles', profile, SCRIPT))
        if error:
            fail(problems, f'{profile}: {error}')
            continue
        assert_prompts(problems, profile, payload)

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: both review-code swarm prompts forbid in-place mutation across '
          f'{len(found)} profile(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
