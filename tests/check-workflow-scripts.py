#!/usr/bin/env python3
"""Pin the contract between a Workflow skill's prose and its extracted script."""

import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILLS = ['review-code', 'changes-description']
INLINE_ONLY = ['review-kludge', 'docs-humanize']

FENCE = re.compile(r'^`{3,}js$', re.M)
WRAPPER_LINES = 4
IDENT = re.compile(r'`([A-Z][A-Z0-9_]{2,})`')
INLINE_REVIVED = re.compile(r'pass(?:ing)?\s+the\s+script\s+inline|script\s+inline\s+via', re.I)


def STEP_NEAR(name):
    token = re.escape(name)
    step = r'Step\s+\d+[a-z]?'
    return re.compile(
        r'(?:' + step + r'[^.\n]{0,80}?`' + token + r'`'
        r'|`' + token + r'`[^.\n]{0,80}?' + step + r')')

RULES = """check-workflow-scripts.py — the prose/script seam for the Workflow skills.

what it checks, and what each one is written against:

  every skill in the list has a workflow.js beside its SKILL.md, and that file
  opens with `export const meta` — the Workflow tool refuses a script without
  the meta literal, and a missing file is an invocation that fails at launch
  with the swarm already announced

  no SKILL.md carries a js fence any more, at any backtick count. the script
  moved out so that it stops being re-sent on every launch; a fence drifting
  back would restore the cost silently while the scriptPath instruction beside
  it still read correctly. the pattern is `{3,} rather than exactly four: four
  is used in these files only because the scripts contain three-backtick blocks
  of their own, so nothing makes it the form a later paste would take

  SKILL.md names the absolute invocation path, $HOME/.claude/skills/<skill>/
  workflow.js. the tool does not expand ~, and a skill that stopped naming the
  path would leave the reader to guess it

  SKILL.md does not tell the reader to pass the script inline. that is the
  drift worth catching - a revert to the old instruction - and it is a literal
  phrase rather than a judgement. what this replaced was a check for prose
  "recommending a snapshot", which was polarity-inverted: measured, it fired on
  "Never pass a snapshot scriptPath" (a prohibition, so a false failure) and
  stayed silent on "Use the snapshot scriptPath for a cheap re-run" (the thing
  it was for). a regex over prose cannot tell a prohibition from a
  recommendation, so that check is gone rather than widened

  the inline-only skills' fenced script parses under node as well, wrapped the
  same way. the node check used to cover only the two extracted workflow.js
  files, so a syntax error in an inline script shipped silently and failed at
  launch with the swarm already announced - which is the same failure the
  missing-file check exists against, reached by the other route. the fence is
  read by matching its own backtick count, and an unclosed fence is a failure
  rather than an empty string that parses

  an inline-only SKILL.md carries EXACTLY ONE js fence. the extractor reads the
  first and stops, so a second script would never be checked and would reach
  launch unseen - the same silent failure again, by a third route. refusing the
  second fence is the fix rather than looping over all of them, because a skill
  needing two scripts is a design question and not something a checker should
  quietly accommodate

  a parse failure names the real file and the real line. node reports against a
  temp file that is deleted before the message prints, offset by the wrapper's
  prepended lines and, for an inline script, by the fence's own position - so
  the reader got a path they could not open and a line pointing elsewhere in a
  420-line file. the temp path is matched by BASENAME, because node prints it
  resolved (/private/var/... on macOS) and matching the path as handed to it
  leaves the resolved prefix glued to the substituted one. fence_line is 0 for
  a bare workflow.js, which is what makes the same arithmetic correct for both

  the skills that have NOT been migrated keep their inline fence and have no
  workflow.js, and that is asserted too. a half-migration is the defect:
  workflow-resume names all four Workflow skills and sends every resume at
  $HOME/.claude/skills/<skill>/workflow.js, so a skill moved out of INLINE_ONLY
  without gaining the file leaves that instruction naming a path that does not
  exist. checking only the migrated two could not see it

  no ALL_CAPS identifier that lives only in workflow.js is described as being
  in a step of SKILL.md. this is the regression that happened during the
  extraction: changes-description told its --inline path three times to read
  the HOUSE block "in Step 2", and Step 2 no longer contained it. the
  identifier had moved and the prose had not, so the cheapest path through the
  skill pointed at nothing. the window is wide and takes either order, because
  the first draft matched only two phrasings and missed "see Step 2 for the
  HOUSE block". an earlier escape - skip the identifier if it also appears
  unbackticked anywhere in the file - is gone: it disabled this whole rule on
  one stray mention, and an unbackticked mention was never evidence of
  anything

  workflow.js parses under node, wrapped the way the runtime wraps it — the
  body is an async function, so a bare module rejects its top-level return and
  a naive syntax check reports a failure that is not one. skipped when node is
  absent rather than reported as a pass

  the profile copies are NOT compared against each other here:
  profiles/check-transform.py already compares every tracked file under a
  profile, so the scripts are drift-checked by it and a second copy of that
  logic would go stale

the profile list is derived, not written down

  profile_discovery.discover('skills') answers it: a real directory under
  profiles/ shipping its own .claude/skills, the capability this file asserts
  about. a hardcoded roster keeps passing when a fourth profile arrives and
  simply stops covering it, which is the silent miss discovery removes.

  it is NOT keyed on each skill's own SKILL.md, because a missing one is
  already a FAILURE here for both SKILLS and INLINE_ONLY; keying discovery on
  it would turn that into a silent skip. zero discovered profiles is an error,
  and the discovered count and names go in the ok line
"""


def fail(problems, message):
    problems.append(message)


def node_available():
    try:
        subprocess.run(['node', '--version'], capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def inline_script(md):
    opening = FENCE.search(md)
    if not opening:
        return None, 0
    ticks = opening.group(0)[:-2]
    start = opening.end() + 1
    closing = re.compile(r'^' + re.escape(ticks) + r'$', re.M).search(md, start)
    if not closing:
        return None, 0
    return md[start:closing.start()], md.count('\n', 0, opening.start()) + 1


def check_syntax(path, text, fence_line=0):
    wrapped = (
        'const agent=()=>{};const parallel=()=>{};const pipeline=()=>{};\n'
        'const phase=()=>{};const log=()=>{};const workflow=()=>{};\n'
        'const args={};const budget={total:null,spent:()=>0,remaining:()=>0};\n'
        'async function __body__() {\n'
        + text.replace('export const meta =', 'const meta =', 1)
        + '\n}\nvoid meta; void __body__;\n'
    )
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.mjs', delete=False) as handle:
        handle.write(wrapped)
        tmp = handle.name
    try:
        result = subprocess.run(['node', '--check', tmp], capture_output=True, text=True)
        stderr = re.sub(
            r'[^\s:]*' + re.escape(os.path.basename(tmp)) + r':(\d+)',
            lambda m: f'{path}:{int(m.group(1)) + fence_line - WRAPPER_LINES}',
            result.stderr.strip())
        return result.returncode == 0, stderr
    finally:
        os.unlink(tmp)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  %s' % vacuous('skills'))
        return 1

    problems = []
    have_node = node_available()
    checked = 0

    for profile in profiles:
        for skill in SKILLS:
            where = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
            md_path = os.path.join(where, 'SKILL.md')
            js_path = os.path.join(where, 'workflow.js')
            label = f'{profile}/{skill}'

            if not os.path.isfile(md_path):
                fail(problems, f'{label}: no SKILL.md')
                continue
            if not os.path.isfile(js_path):
                fail(problems, f'{label}: no workflow.js beside SKILL.md')
                continue

            checked += 1
            with open(md_path, encoding='utf-8') as handle:
                md = handle.read()
            with open(js_path, encoding='utf-8') as handle:
                js = handle.read()

            if not js.startswith('export const meta = {'):
                fail(problems, f'{label}: workflow.js does not open with the meta literal')

            fences = len(FENCE.findall(md))
            if fences:
                fail(problems, f'{label}: SKILL.md carries {fences} js fence(s); '
                               f'the script belongs in workflow.js')

            path_literal = f'$HOME/.claude/skills/{skill}/workflow.js'
            if path_literal not in md:
                fail(problems, f'{label}: SKILL.md never names {path_literal}')

            revived = INLINE_REVIVED.search(md)
            if revived:
                fail(problems, f'{label}: SKILL.md tells the reader to pass the script inline '
                               f'({revived.group(0)!r}); the script is passed by path now')

            for name in sorted(set(IDENT.findall(md))):
                if not re.search(r'\b' + re.escape(name) + r'\b', js):
                    continue
                for stray in STEP_NEAR(name).finditer(md):
                    fail(problems, f'{label}: prose places `{name}` in a step of SKILL.md '
                                   f'({stray.group(0).strip()!r}), but it lives in workflow.js')

            if have_node:
                ok, stderr = check_syntax(js_path, js)
                if not ok:
                    fail(problems, f'{label}: workflow.js does not parse:\n{stderr}')

        for skill in INLINE_ONLY:
            where = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
            md_path = os.path.join(where, 'SKILL.md')
            label = f'{profile}/{skill}'
            if not os.path.isfile(md_path):
                fail(problems, f'{label}: no SKILL.md, but it is listed as inline-only')
                continue
            if os.path.isfile(os.path.join(where, 'workflow.js')):
                fail(problems, f'{label}: has a workflow.js but is still listed in '
                               f'INLINE_ONLY; move it to SKILLS so its seam is checked')
            with open(md_path, encoding='utf-8') as handle:
                md = handle.read()
            fences = FENCE.findall(md)
            if not fences:
                fail(problems, f'{label}: no js fence in SKILL.md and no workflow.js '
                               f'either, so workflow-resume names a path that does '
                               f'not exist for it')
                continue
            if len(fences) > 1:
                fail(problems, f'{label}: SKILL.md carries {len(fences)} js fences; only the '
                               f'first is syntax-checked, so a parse error in a later one '
                               f'reaches launch unseen')
                continue
            js, fence_line = inline_script(md)
            if js is None:
                fail(problems, f'{label}: the js fence in SKILL.md is never closed, so no '
                               f'script can be read out of it')
                continue
            if have_node:
                ok, stderr = check_syntax(md_path, js, fence_line)
                if not ok:
                    fail(problems, f'{label}: the inline script in SKILL.md does not '
                                   f'parse:\n{stderr}')

    if not have_node:
        print('note: node is absent, so the syntax check was skipped')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f"ok: {checked} migrated + {len(INLINE_ONLY) * len(profiles)} "
          f"inline-only skill(s) across {len(profiles)} discovered "
          f"profile(s): {', '.join(profiles)}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
