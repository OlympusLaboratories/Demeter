#!/usr/bin/env python3
"""Drive the swarm verify stages under node and pin the implementer and advisor rules."""

import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, names, vacuous

SKILLS = os.path.join('.claude', 'skills')
WORKFLOWS = ('review-code', 'changes-description', 'docs-humanize', 'review-kludge')
ADVISOR = 'Advisor said:'
RESTATE = '`Bash` with the command `true` and a `description` of up to 1,000 characters that begins exactly with `Advisor said:`'
RELAY = "in a `Bash` call with the command `true` whose `description` begins with `%s advisor said:`"
OPENS = ['BEFORE YOU ANSWER, open every file you judge, at its absolute path under /planted/root', 'You can read every file there.',
         'an answer given from the diff alone is a guess, and so is an empty one']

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

  review-code sizes itself. an agent ran a large change at scale 1 to save
  quota, so the scale is worked out from the payload, and the one passed in
  can only raise it. driven on both sides of every threshold, with an
  identical copy counted at its full size

  review-code refuses a diff that is not whole: a changed file with no
  section, a hunk with fewer lines than its own header counts, a header with
  its hunks dropped, or a copy of a file that is not shown. renames, mode
  changes, binaries, empty files, odd paths and stripped blank lines are whole.
  a section belongs to a file by its exact name: `a z.py` once stood in for
  `z.py`. a file with two sections, which is how git shows a link that became a
  file, counts both. the newline that ends the diff is not a context line. a
  section for a file that the list leaves out is refused too: every finding
  about that file was dropped as out of scope, and the review counted. a
  payload an older version saved, with a [TRUNCATED note, is refused with the
  instruction to start again, and a submodule printed as a log with the git
  option that prints a diff
  NOT caught, because the script cannot read the repository: a whole hunk
  dropped, a file dropped from both the list and the diff, and a false claim
  that a file is an identical copy

  `complete` is false when a location went unverified, when one claim of a
  location drew no verdict although its neighbour did, and when one skeptic of
  a panel died. a usage limit reached mid-run leaves exactly that last one, and
  the two votes left still confirm every finding. it is false too when any
  skeptic skipped a claim, and a claim whose majority is not reached is
  UNVERIFIED: one refutation beside two silences once dropped a finding. such a
  claim is never confirmed as well: one vote of three once put a claim in both
  lists, and a finding can be acted on before the review is run again

  a skeptic whose ballot leaves out a claim is ASKED AGAIN, at most twice, and
  told which claims it left out. two skeptics once returned an empty ballot, and
  the whole review had to run again. the fullest of its ballots counts, one that
  is still short leaves the review incomplete, and a skeptic that dies when asked
  again keeps the ballot it gave

  every reviewer and skeptic prompt says AFTER THE DIFF to open the files first,
  and that it can read them. in one run 22 of 23 agents on the cheaper Codex
  model ran no command at all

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

  every delivered swarm prompt carries the `Advisor said:` rule: a Bash call
  whose command is `true` and whose description restates the advice, because a
  tool input is stored word for word and a long text line is summarized. a
  workflow agent's recorded tool list carries the advisor, so it can call it,
  and only the calling agent can read the reply, while tools/agent-watch looks
  for the restatement in that agent's own transcript

  the implementer spawn in fix-freeform, fix-linear and fix-feedback is
  pinned on effort "xhigh" and carries the `Advisor said:` rule with its
  1,000-character limit and the instruction to carry the line in its report.
  the session relays that line in a Bash description too, in both fix skills,
  fix-feedback and spec, because a long relay written as text is summarized.
  11 of 38 past subagent transcripts that called the advisor restated it,
  though the rule reached them in the injected CLAUDE.md

  a MESSAGE GOES TO THE AGENT ID, never to a name. in 43 sessions the spawn
  named no agent, and the send to `implementer` failed; in 2 more the name had
  moved to a newer agent. both fix skills, fix-feedback, autopilot, pause,
  unpause and spec carry the rule, `name` is passed only where the tool has the
  field, and a fresh agent starts only with no ID or on a failed send, and gets
  the message that could not be sent. no .md file of any skill has `implementer`
  or `designer` alone in backticks, or straight after "to" or "to:", which is how
  the name was written as an address.
  unpause puts the recorded ID back before the step that restores the swarms,
  because the swarms and the watchers after it can need the implementer at once.
  NOT caught: a name used as an address in other words, and a session that does
  not obey the text

  NO KILL BY NAME OR PATTERN. several runs share one machine, and three past
  subagents ran `pkill -f` on tests/run-all.sh, which matches the suite of every
  worktree. two review-code agents ran a pattern kill too. so the implementer
  and executor briefs of fix-freeform and fix-linear, the fix-feedback brief and
  review-code's prompts allow only the ID that the agent got when it started the
  process. an ID that `pgrep` finds is the same mistake, so the rule covers it.
  in review-code it is read from every reviewer and skeptic prompt that the
  driven runs deliver, an asked-again one included, because the sentence can stay
  in workflow.js and reach no agent. NOT caught: an agent that does not obey the
  text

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
  an initiative. an initiative also gets a description, whose existing text is
  never replaced unasked, and a project does not. it reads a brief as its input
  and never updates one. /refine-brief points at the same file, writes nothing
  to Linear before the approval, never changes the user's notes, and fills an
  initiative's description only when it is empty. questions.md is adapted from
  Spec Kit, so it keeps that project's copyright and permission notice

  --approve-plan APPROVES A FINISHED PLAN IN ADVANCE and never waives one. both
  fix skills resolve `fix_approve_plan`, forbid the run to turn it on itself,
  keep every open question of the plan a question, and run one exact command
  after every plan publish. the command clears the turn-end hold before the
  tick, because the tick exits 3 on a machine with no self-hosted store and a
  clear after it would never run. a stacked run ticks `implement@1`, because
  `implement` is not on its page. autopilot publishes a missing plan page
  before the push and clears the hold that publish sets. it goes by the note on
  the plan item, never by the flag's value now, and its own tick is a plain
  `plan=done`, so it cannot record an approval in advance that never happened.
  amend.md has a row for each late value: a late true sends the plan back for
  its irreversible steps first, and a late false assumes no plan link. pause
  and unpause carry the value over.

  a RESUMED RUN LOADS ITS SKILL before any step file. unpause invokes the
  recorded autopilot, fix-linear or fix-freeform and no other skill, for its
  rules only, because a step file holds none of the whole-run rules. the load
  must stand before the first path that unpause names in the folder of any of
  the three. it then opens the file of the step it resumes in, or the fix
  skill's SKILL.md for the close-out, which has no file. pause records the fix
  skill that handed the run over, which the close-out needs. NOT caught: the
  load moved below a step file that unpause names without its folder

  a FIX RUN STANDS IN ITS REPOSITORY when it can, and asks for none at Step 0.
  fix-linear takes the repository from the ticket, fix-freeform from the
  request. that is the first thing in Step 0, because the flags, the
  checklist and the first ping read the folder the shell stands in. one
  checkout found is a move, and everything else goes on from there. Step 2
  settles the repository, only when a file must change, because EnterWorktree
  refuses every path from outside one: from the ticket or the request, the
  spec and the code, and then by the one question. a late move reads the
  settings again and re-seeds the page. both skills carry the same search, on
  one line and with no variable, because four other forms were refused in a
  session whose rules allow `find` and `grep`. the `cd` is proved by a `pwd`
  in the next call. unpause moves to the recorded repo root first, and
  reclaim.md says that an exit returns to the folder of entry. the order of
  decision and question is check-no-repository-run.py's.
  NOT caught: a repository that the run read wrongly from the request

  WORK THAT NEEDS NO COMMIT keeps its plan and its checks. fix-linear cut a
  branch for every ticket and had no step that closes one without a commit,
  and fix-freeform had no such path at all. so branch.md decides first,
  plan.md decides again when a plan lists no file, and no-code.md holds the
  path in each skill. the plan stays because nobody reviews a change
  request there. a failed or unrun check, an open human step of any tag and a
  check that only the user can do each hold the close, and only the user waives
  one. an open `Before merge` step holds the work itself, because no merge comes
  later to hold, and --merge false holds an infrastructure apply, which is the
  landing. a step that needs a file goes back to Step 2 for a branch and a new
  approval. --autopilot false changes nothing on the ticket. a fix-freeform run
  has no ticket, so it ends with its closing ping and its report. unpause asks
  for no branch and no worktree there, and a run saved with the repository
  `none` resumes from any folder. NOT caught: a run that takes work that needs
  code for work that does not

  a HUMAN STEP is read before any code and holds the landing. plan-tasks and
  fix-linear carry the same three template lines, so neither can change the
  form alone. fix-linear ticks a box only on a passed confirmation or the
  user's word, removes `needs human` after the last one, and writes nothing on
  --autopilot false. it also moves an open ticket to the team's first started
  state before any plan, never moves a closed one, and never stops on a failed
  move. autopilot reads the tickets again at each landing: the
  direct push, the apply and the merge. the order on the run checklist is not
  enough, because it never held the apply and a re-seed drops it. it never arms
  auto-merge for a ticket with the section, moves held commits off the local
  default branch, and holds nothing on a --merge false change request. a
  confirmation command that could leak or change something is not run. a reply
  with no description field is a failed read, never a ticket with no steps. the
  steps are printed in the chat, and neither that question nor the re-auth one
  carries a step or a command. the home
  copy's `pull request` is read as `merge request` before matching. NOT caught:
  an agent that does not obey the text

  the PHASE LABEL has one form in three skills, so none can change it alone.
  refine-brief titles a brief `Phase <n>: <name>`, plan-tasks reads the number
  there or in the spec's title and puts `Phase › Phase <n>` on every ticket,
  parents and subtasks included, and next-task orders by that number. plan-tasks
  once added no such label, and next-task lets a ticket without one start at
  any time. NOT caught: a run that reads the wrong number

  eight step files of autopilot keep their MAIN RULES: when a run may ask, how a
  deploy is verified and that a failed one is never repaired, the diagram that
  never holds the merge, the login gate, the checkout that is reclaimed only
  after the merge landed, the order of a stack, the watch that is re-armed when
  it expires, the check result that counts only for the pushed commit, the second poll that green needs and what replaces it where a waived or an apply check stays unmet, and the steps a run does itself before its closing ping. cutting
  one of them from every copy used to fail nothing. NOT caught: text that
  contradicts a pinned sentence elsewhere in the file

  an APPLY COUNTS ONLY AFTER THE LAST PUSH. apply.md once matched the bot's
  notes by directory alone, so a note for an older commit let the merge
  through. it now reads when the remote branch's ref moved, counts no note when
  the fetch fails or git prints no time, and counts an apply note only when it
  is newer than the apply comment. no comment goes up while an earlier one
  still waits for a result, because that result would pass for the new one. an
  error is a result, because a failed apply posts no apply marker.
  directories come from every plan note, and one with no result ends in an
  escalation, at the second expiry because the first can come a minute after the
  comment. the fetch names both refs, because a single-branch clone updates
  no tracking ref without them, and it braces the branch name, because zsh
  reads `$BRANCH_NAME:r` as a modifier. unpause points at that rule and
  stack.md reads the member's own repository. merge.md takes the base check
  again for a branch that is behind, before the push that would make its count
  zero, and with no finding goes to Step 5, which leads to the apply again. NOT
  caught: a clock that is minutes wrong

  next-task sets `triage` WHEN THE USER NAMED THE VIEW. the script holds every
  ticket in triage without it, so with that sentence gone a view of Triage
  gives "nothing can start" and no error

  `fix_approve_plan` is OFF UNLESS THE USER TURNS IT ON. every skill-env.sh is
  run under an empty HOME and must print false, and every profile's
  environment.json.example, the ones with no skills of their own included, must
  carry false. a default of true would stop every unflagged run asking

  the roster comes from profile_discovery.discover("skills"). zero
  discovered profiles is an error. a missing artefact is reported against
  its profile, and that scan runs before the node gate, so a box without
  node still names it. without node the driven half does not run, and
  that fails"""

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
    let skeptics = 0
    return (prompt, opts) => {
      if (opts.phase === 'Review') {
        lens += 1
        if (lens > (scenario === 'shared' ? 2 : 1)) return { findings: [] }
        return { findings: LOCATIONS.map(([file, line]) => ({ file, line, severity: line === 7 ? 'low' : 'high', summary: 's' + file + line + (lens > 1 ? ' again' : ''), failure_scenario: 'f' })) }
      }
      skeptics += 1
      if (scenario === 'one dead' && skeptics === 1) return null
      const numbers = [...prompt.matchAll(/^Claim (\d+) \(/gm)].map((m) => Number(m[1]))
      const first = prompt.startsWith('You are skeptic #1 ')
      const ask = Number((prompt.match(/^This is ask (\d+) of 3\./m) || ['', '1'])[1])
      if (scenario === 'dies when asked again' && ask > 1) return null
      if (first && (scenario === 'empty twice' && ask < 3 || scenario === 'worse each time' && ask > 1)) return { verdicts: [] }
      const silent = ['skip', 'shared'].includes(scenario) || ['one refutes', 'one upholds'].includes(scenario) && !first
        || first && ['one silent', 'worse each time', 'dies when asked again'].includes(scenario)
      const named = silent ? numbers.filter((n) => n !== 1) : numbers
      return { verdicts: named.map((claim) => ({ claim, real: !(scenario === 'one refutes' && claim === 1), reason: 'r' })) }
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
  calls.push({ label: String(opts.label || ''), model: opts.model, effort: opts.effort, advisor: plan.advisor.every((needle) => prompt.includes(needle)), opens: plan.opens.every((needle) => prompt.lastIndexOf(needle) > prompt.lastIndexOf(plan.args.diff)), stops: prompt.includes(plan.stops), leftOut: (prompt.match(/gave no verdict for claim\(s\) ([\d, ]+)\./) || [])[1], locations: (prompt.match(/^Location: /gm) || []).length, files: [...new Set([...prompt.matchAll(/^Location: (\S+):\d+$/gm)].map((m) => m[1]))] })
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



def section(name, lines):
    return (f'diff --git a/{name} b/{name}\n--- a/{name}\n+++ b/{name}\n@@ -0,0 +1,{lines} @@\n' + '+x\n' * lines)


def change(files, lines):
    names = [f'f{number}.py' for number in range(files)]
    return {'files': '\n'.join(f'M\t{name}' for name in names),
            'diff': section(names[0], lines - files + 1) + ''.join(section(name, 1) for name in names[1:])}


def replaced_link(name, lines):
    return (f'diff --git a/{name} b/{name}\ndeleted file mode 120000\n--- a/{name}\n+++ /dev/null\n@@ -1 +0,0 @@\n-target\n'
            + section(name, lines).replace('--- a/', 'new file mode 100644\n--- a/'))


HEAD_ONLY = 'diff --git a/b.py b/b.py\n--- a/b.py\n+++ b/b.py\n'
COPY = '[IDENTICAL COPY: b.py has the same hunks as a.py]\n'
SCALES = (
    ('5 files and 150 lines', change(5, 150), 1, 1), ('5 files and 151 lines', change(5, 151), 1, 2),
    ('6 files', change(6, 6), 1, 2), ('1000 lines', change(1, 1000), 1, 2), ('1001 lines', change(1, 1001), 1, 3),
    ('1001 lines at scale 2', change(1, 1001), 2, 3), ('40 files', change(40, 40), 1, 2), ('41 files', change(41, 41), 1, 3),
    ('one line at scale 3', change(1, 1), 3, 3), ('one line with no scale', change(1, 1), None, 1),
    ('an identical copy counted', {'files': 'M\ta.py\nM\tb.py', 'diff': section('a.py', 100) + COPY}, 1, 2),
    ('a small file whose name ends in the name of a large one', {'files': 'M\ta z.py\nM\tz.py', 'diff': section('a z.py', 1) + section('z.py', 1001)}, 1, 3),
    ('a link replaced by a large file', {'files': 'T\tlink', 'diff': replaced_link('link', 1001)}, 1, 3),
    ('a second link replaced, with only the removal alike', {'files': 'T\ta.py\nT\tb.py', 'diff': replaced_link('a.py', 1) + HEAD_ONLY + COPY
     + section('b.py', 1001)}, 1, 3),
)
WHOLE = {
    'a rename, a mode change, a binary and an empty file': {
        'files': 'R100\told.py\tnew.py\nM\trun.sh\nM\tlogo.png\nA\tempty.txt',
        'diff': 'diff --git a/old.py b/new.py\nsimilarity index 100%\nrename from old.py\nrename to new.py\n'
                'diff --git a/run.sh b/run.sh\nold mode 100644\nnew mode 100755\n'
                'diff --git a/logo.png b/logo.png\nindex 1..2 100644\nBinary files a/logo.png and b/logo.png differ\n'
                'diff --git a/empty.txt b/empty.txt\nnew file mode 100644\nindex 0000000..e69de29\n'},
    'paths with a space and a quote': {
        'files': 'M\ta b.py\nM\t"q\\"q.py"',
        'diff': section('a b.py', 1) + section('q', 1).replace('a/q b/q', '"a/q\\"q.py" "b/q\\"q.py"')},
    'names with no prefix, with other prefixes, and with a space at the end': {
        'files': 'M\ta b.py\nM\tc.py\nM\tconfig ',
        'diff': section('a b.py', 1).replace('a/a b.py b/a b.py', 'a b.py a b.py') + section('c.py', 1).replace('a/c.py b/c.py', 'i/c.py w/c.py')
                + section('config ', 1)},
    'a submodule in the short format': {
        'files': 'M\tlib', 'diff': 'diff --git a/lib b/lib\nindex 1..2 160000\n--- a/lib\n+++ b/lib\n@@ -1 +1 @@\n-Subproject commit 1\n+Subproject commit 2\n'},
    'blank context lines': {'files': 'M\ta.py', 'diff': 'diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1,3 +1,3 @@\n\n-x\n+y\n\n'},
}
CUT = {
    'a file with no section': section('a.py', 2),
    'a hunk cut short': section('a.py', 2) + section('b.py', 9).replace('+x\n' * 9, '+x\n[... 8 lines omitted]\n'),
    'a header with its hunks dropped': section('a.py', 2) + HEAD_ONLY,
    'a replacement cut off at the end': section('a.py', 2) + HEAD_ONLY + '@@ -1,2 +1,2 @@\n-x\n+y\n',
    'only a file whose name ends the same way': section('a.py', 2) + section('x b.py', 1),
    'a bare header': section('a.py', 2) + 'diff --git a/b.py b/b.py\n',
    'a copy of a file that is not shown': section('a.py', 2) + COPY.replace('as a.py', 'as c.py'),
}

REMEDIES = {
    '[TRUNCATED: 1 file is identical to a.py: b.py]\n': 'Start the review again',
    'Submodule b.py 1..2:\n  > a commit in it\n': '--submodule=short',
}
ASKS = {
    'all': (9, True, 0, 0),
    'empty twice': (15, True, 0, 0),
    'one silent': (15, False, 3, 0),
    'worse each time': (15, False, 3, 0),
    'dies when asked again': (12, False, 3, 0),
}

ARGS = {
    'review-code': {'defaultBranch': 'main', 'files': 'M\ta.py\nM\tb.py', 'diff': section('a.py', 1) + section('b.py', 1), 'repoRoot': '/planted/root', 'scale': 1},
    'changes-description': {'defaultBranch': 'main', 'files': 'M\ta.py', 'diff': 'diff --git a/a.py b/a.py\n+x\n', 'context': 'the digest', 'rounds': 1, 'oneShot': False},
    'docs-humanize': {'source': '# The rota\n\nThe ingest service retries a failed batch three times before it gives up.\n', 'sourceMeta': {'kind': 'markdown', 'title': 'the rota', 'isOwn': True}, 'purpose': 'an on-call engineer reads this', 'rounds': 1},
    'review-kludge': {'scopeDescription': 'the driver', 'scale': 1, 'areas': [{'name': 'alpha', 'paths': 'alpha.ts', 'summary': 's'}]},
}

LOOPS = {
    'changes-description': ('editor:fact-fix', 'fact-recheck'),
    'docs-humanize': ('editor:repair', 'audit:recheck'),
}

SAVED = '~/.claude/pause-state/<repo>--<%s>.spec.md'
GATE_CLEAR = '~/.claude/hooks/notify.py --gate-clear \\\n  && ~/.claude/scripts/run-checklist.py tick <items>.json \\\n'
IN_ADVANCE = "    'plan=done:approved in advance by --approve-plan'"
REAUTH_ASK = '`Have you reauthenticated? <what expired>. The steps are in the chat.`'
PLAN_URL = ' \\\n    --run plan_page=<the published plan url> --publish\n'
SPAWN = '`effort: "xhigh"`, and `name: "implementer"` only where the tool has a `name` field'
KEEP_ID = '**Keep the agent ID that the spawn returns, and send every message to that ID, never to a name.**'
NAMED_ADDRESS = re.compile(r'`(?:implementer|designer)`|\bto:? ["\']?(?:implementer|designer)\b')
UNSENT = 'the message that you could not send'
PATTERN_KILL = '`pkill`, `killall` or an ID found by name or pattern'
FIRST = '## Step 0: Resolve the Defaults\n\n### Stand in %s repository, when %s names one\n\n**Do this before any other command.**'
CHECKOUTS = ("find . -maxdepth 4 -path ./Library -prune -o -path '*/.git/config' -print0 2>/dev/null | xargs -0 grep -HA2 -F '[remote \"origin\"]' "
             "| grep -iE '[:/]<owner/name>(\\.git)?/?$'\n")
NO_FILE = (
    '**It needs no repository, so never ask for a checkout here**',
    '**It keeps the plan, the approval and the checks**', 'Never remove either one: Rule 1 leaves that to the user.',
    '**Record `--review` as `false`, whatever it was**', '**Every checkout is read-only for the whole run**',
    '**Under `--autopilot false`, the implementer does only the steps that stay on this machine**', 'The ban on stopping any other one stays.',
    '3. **Skip every open item of the page except `arm`, `plan`, `implement`, `verify` and `close`, in one command.**',
    '**Under `--merge false`, no infrastructure apply runs**, because an apply is the landing.',
    '**Under `--approve-plan true`, two more kinds of step go in `questions`**: an infrastructure apply that this run does, '
    'and a step that interrupts other people',
    '**A plan that lists a file, also in one step, ends this path**',
    '**`implement` stays `pending` while a step that it waits for is open**, or every later tick exits `1`. Leave `implement` out of the approval tick when the plan has such a step, '
    'and set it back to `pending` before you `add` one later.',
    'One that the work needs first takes `--after plan --blocks implement`, one between two steps takes `--after plan --blocks verify`, and any other takes `--after implement --blocks verify`.',
    'Start no step that depends on it before the main session says that it succeeded.',
    '**Do only the steps that the approved plan names.**', '**Start no step that waits for the user**', '**Stop at a step that needs a changed file in any repository**',
    'A check that nobody could run is reported as not checked, never as passed.',
    '**When a file must change, the main session goes back to Step 2 for the repository and a branch.**',
    'Then get a revised plan that names the steps already done, and its approval by the plan gate, before any more work.',
    '**the main session repeats each check that only reads, itself**',
    '**The user can waive a check or a step in their own words, and you never can.**',
    '**Never hand this run to `autopilot`**')
ONE_REPOSITORY = '**One checkout is left, or several of one repository**'
FIRST_NAME = ('\ngit config user.name || id -un\n', '**Never build a branch name with an empty first name.**')
RESTORE_ID = "**Then put the implementer's recorded agent ID back on the items file**"
FIX_RUN = {
    'SKILL.md': ('| `--approve-plan [true\\|false]` | `fix_approve_plan` | `true` approves the finished plan without asking.',
                 '**No step goes in a question dialog.**',
                 "at the agent ID in `run.implementer` of the checklist's items file, never to a name"),
    're-auth.md': ('1. **Print the steps in the chat**', REAUTH_ASK),
    'start.md': ('`fix_ping`, `fix_spec` and `fix_approve_plan`, lay any flag the user passed over the top',
                 CHECKOUTS, 'Search the folder that this session started in.',
                 '**A repository is its forge host and its path together.** `git@host:org/api.git` and `https://host/org/api` are one repository',
                 'leave out every checkout of another host.', ONE_REPOSITORY,
                 'Run `cd <checkout>` in a command of its own, then `pwd` in the next call.',
                 '**Nothing here asks for a checkout, and nothing here stops for the lack of one.**',
                 'go on from where the shell stands. Search for nothing and move nowhere.',
                 '**None is left, several repositories are, or `pwd` shows another folder**: go on from where the shell stands.',
                 'Pass `none` when '),
    'branch.md': ('mv -f ' + SAVED % 'old branch' + ' \\\n  ' + SAVED % 'new branch' + '\n',
                  '**In doubt with no repository known, it needs none.**',
                  'A setting that no repository holds, a service, a tag', '**When the work changes no file, cut no branch and look for no checkout**: skip the rest of this file',
                  'A repository counts only when it holds the file that must change, or the folder that a new file goes in.',
                  '- **The shell stands in it**: do *After a move* when `run.repo` in the items file, a name without its owner, is another one, such as `none`. Then go on to 2a.',
                  'Leave out the checkouts of another host by the rule there', ONE_REPOSITORY + ': ask nothing.',
                  'Run `cd <checkout>` in a command of its own, then `pwd` in the next call.',
                  '**Nothing above gives the repository, or several repositories are left**: only now, ask with `AskUserQuestion` which checkout to use.',
                  '**The repository is known and no checkout of it is left, or `pwd` shows another folder: stop and change nothing.** Clone nothing.',
                  'I changed no file and cut no branch.',
                  'in a session started in that checkout, or in your home folder when the checkout is in it.\n',
                  '**On that stop, and on the answer `Stop`, close the page**',
                  'Run `~/.claude/scripts/skill-env.sh check` again. Keep the ten flag values, and take every other value from the new output.',
                  ' Re-seed the page by the recipe of 2b check 1, without `--iac`. Pass the new `--repo`, `--branch` and `--request-name`',
                  'put `ARTIFACT_STORE=<run.store>` before the `publish-artifact.sh` that updates it.'),
    'no-code.md': NO_FILE,
    'plan.md': (
        SPAWN, RESTATE, 'carries each such line verbatim', RELAY % "Implementer's", KEEP_ID, PATTERN_KILL,
        "'plan=in-flight:the plan from the implementer' --run implementer=<agent ID>\n", 'at the ID in `run.implementer` of the items file',
        '**When `plan` is already `done` or `skipped`, tick it in that state instead**',
        '**Spawn a fresh one only when there is no ID there, as on an older run, or when a send to it returns `"success":false`**', UNSENT,
        '`~/.claude/skills/spec/questions.md`', 'the cap here is 5',
        'render-plan.py <plan>.json --requirements \\\n  > ' + SAVED % 'branch' + '\n',
        '**An answer that asks to spec it out turns `--spec` on.**',
        '**Never turn `--approve-plan` on yourself**',
        '- Whether `--approve-plan` is on. When it is, nobody reads the plan before the work starts, so `questions` also names every step that cannot be undone or that costs money',
        '**Under `--approve-plan true`, the flag is the approval, so ask nothing.** A plan is finished only when its `questions` field is empty.',
        'Ask each open question first, one `AskUserQuestion` call for each',
        'Where `AskUserQuestion` is unavailable, stop and report the open questions.',
        'After **every** plan publish, a revision included',
        '**On a run already seeded as a stack, tick `implement@1` instead of `implement`**',
        GATE_CLEAR + IN_ADVANCE + " 'implement=in-flight:the approved plan'" + PLAN_URL),
    'explore.md': ('`mechanical` or `judgement`', '`Done when:` line'),
    'build.md': ('forbids touching any other', 'forbids every git write', 'restates the no-comments rule', 'on stopping a process', 'never starts a second round',
                 'every path the executor changed'),
    'deliver.md': ('**Then append the requirements block', '`--ping`, `--spec`, `--approve-plan` — as'),
}

HUMAN_STEPS = (
    '`## Human steps` section', '`needs human`',
    '\n- [ ] **Before start:** <what the person does>. Confirm: <a command or a page, and what it shows>.\n',
    '\n- [ ] **Before merge:** <what the person does>. Cannot be confirmed by an agent.\n',
    '\n- [ ] **After merge:** <what the person does>. Confirm: <a command or a page, and what it shows>.\n',
)

LOAD = ('**Then load the rules of the skill the run is in, before you open any of its step files.** When the state file records a step of '
        '`autopilot`, `fix-linear` or `fix-freeform`, invoke that one skill with the `Skill` tool and no arguments.')

PROSE = {
    'plan-tasks/SKILL.md': HUMAN_STEPS[1:] + (
        '\n## Human steps\n', '**Every ticket with a human step gets the label `needs human`**',
        '**Never repeat a step in Notes or How to build it.**', '4. **Every human step in full**',
        '**For a spec of one phase, `Phase › Phase <n>`**', 'use the number of the `Phase <n>: <name>` brief that covers the same work',
        'With no brief of that form, there is no phase label, unless the text says that the spec itself is a phase. Then ask',
        '**A `--label` from the `Phase` group, or named `Phase <n>`, is the phase label.**',
        '**Every ticket also gets each scope label from Step 2e: every simple task, every parent and every subtask.**',
        '**Once the user has approved the plan, and never before, read `~/.claude/skills/plan-tasks/create.md` and follow it.**'),
    'plan-tasks/create.md': HUMAN_STEPS[:2] + (
        '**On a run with a phase label, print `Next: /next-task <initiative or project>` instead**',),
    'next-task/SKILL.md': ('`phase` is the number in the ticket\'s phase label, such as 1 for `Phase 1` in a label group named `Phase`.',
                           '**Set `triage` to true beside `tickets` when the user named the view itself.**'),
    'refine-brief/templates.md': ('A phase brief is titled `Phase <n>: <name>`',),
    **{f'{skill}/{file}': needles for skill in ('fix-freeform', 'fix-linear') for file, needles in FIX_RUN.items()},
    'fix-linear/start.md': FIX_RUN['start.md'] + (
        FIRST % ("the ticket's", 'it'), 'A failed read is never a ticket with no `Repo:` line.'),
    'fix-freeform/start.md': FIX_RUN['start.md'] + (
        FIRST % ('the right', 'the request'), 'A repository that the request names only as an example is never the one.'),
    'fix-freeform/plan.md': FIX_RUN['plan.md'] + (
        '- When the work changes no file in any repository, the plan leaves out `files`, the `files` of every step, `branch`, `base` and `branch_mode`',
        '**A plan needs no commit only when it has no `files` and none of its steps has `files`.** Then open '
        '`~/.claude/skills/fix-freeform/no-code.md` and switch to that path before you render the plan',
        'On the path in `no-code.md`, open that file again instead.'),
    'fix-freeform/branch.md': FIX_RUN['branch.md'] + (
        '**First decide from the request whether the work changes a file in any repository, and say which in one line.**',
        'A request that names no repository is a sign, never proof.', '**In doubt, the work needs a commit when its repository is known**',
        'A checkout that item 4 found counts as one that is left.',
        '2. Do Step 1a, items 1 and 4 of Step 1b, and Step 1c again, in `~/.claude/skills/fix-freeform/request.md`.'),
    'fix-freeform/request.md': FIRST_NAME + ('Outside every repository there is no tree: skip this item, and Step 2 sends you back to it after a move.',
                                '**Never ask here which checkout to use**'),
    'fix-freeform/no-code.md': FIX_RUN['no-code.md'] + (
        '**`--merge false` holds only an infrastructure apply**',
        '**The work is done only when no step is open, and every check passed or was waived by the user.**',
        '**Then do Step 11 of `~/.claude/skills/autopilot/close.md` in this session**: the rule at its top, then items 4 and 5.',
        '**On `--autopilot false`, skip Step 11.**'),
    'fix-linear/plan.md': FIX_RUN['plan.md'] + (
        'escalate by Step 2b before the first edit, which also moves the saved `--spec` file',
        '- When the work changes no file in any repository, the plan leaves out `files`, the `files` of every step, `branch`, `base` and `branch_mode`',
        '**A plan needs no commit only when it has no `files` and none of its steps has `files`.** Then open '
        '`~/.claude/skills/fix-linear/no-code.md` and switch to that path before you render the plan',
        'On the path in `no-code.md`, open that file again instead.'),
    'fix-linear/branch.md': FIX_RUN['branch.md'] + (
        '**First decide from the ticket whether the work changes a file in any repository, and say which in one line.**',
        'A `Repo:` line that names no repository is a sign, never proof.', '**In doubt, the ticket needs a commit when its repository is known**',
        'Never guess from the Linear project.', 'Do Steps 3 to 3h in `~/.claude/skills/fix-linear/context.md` now, and do not repeat them later.',
        'A checkout that item 5 found counts as one that is left.',
        '2. Do Steps 1a and 1c again, in `~/.claude/skills/fix-linear/ticket.md`',
        '**When Step 1d moved the ticket, move it back to the state that it had before**', 'leave it where it is when somebody moved it since.'),
    'fix-linear/explore.md': FIX_RUN['explore.md'] + ('Outside every repository, and in a checkout that the work reads nothing from, there is no tree to check, so skip the three commands there:',),
    'fix-linear/no-code.md': FIX_RUN['no-code.md'] + (
        '**`--merge false` holds only an infrastructure apply, never the close of a ticket without one**',
        '**A step that changes a live system depends on each open `Before start` and `Before merge` step.** '
        'The implementer never starts it before the main session says that the step is done.',
        '**An open `Before start` or `Before merge` step holds every step that changes a live system**',
        'asks by item 4 of Step 1e, before that work and not at the close.',
        '**Close the ticket only when no step is open, and every check passed or was waived by the user.**',
        '**A check that failed, or that nobody ran, keeps the ticket open** and closes no parent.',
        '**So does an open human step, whatever its tag, and a check that only the user can do.**',
        '**Then do Step 11 of `~/.claude/skills/autopilot/close.md` in this session**: the rule at its top, then items 1, 4 and 5.',
        '**On `--autopilot false`, skip Step 11 and change nothing on the ticket**'),
    'fix-linear/context.md': ('Under `--approve-plan true`, say the same: there is no plan to approve.',),
    'fix-linear/ticket.md': FIRST_NAME + (
        'Write down the state that the ticket had, beside the ten flag values',
        'Run that only while the shell stands in this repository. In any other folder, and outside every repository, do this check after Step 2 has settled the repository,',
        '**Step 0 already read the ticket this way**',
        '**When the shell does not stand in it, skip both commands** and say that no landed commit could be confirmed.',
        'move the ticket to In Progress, so that no other session picks it.** Do this when the ticket is work to do and its '
        '`statusType` is `triage`, `backlog` or `unstarted`.',
        'set the one whose type is `started`, with the lowest position where there are several',
        'never move a completed or canceled one back, not even on `Work it anyway`',
        '**On `--autopilot false`, move nothing.**',
        '**A move that fails never stops the run.**'),
    'fix-linear/human-steps.md': HUMAN_STEPS + (
        '### 1e. Read the human steps — before any code', '**No section means no human steps**',
        'a default read can leave the field out, and a reply without it is a failed read, never a ticket with',
        'with the `ping` skill at level `blocked`, naming the ticket and the step',
        '2. **Print every step that is still open in the chat, by `fix-linear` Rule 13**',
        'print its steps again, then ask** with `AskUserQuestion`',
        'question `<ticket>: is <the step in a few words> done? The steps are in the chat.`',
        '**Tick a box only when its confirmation passed or the user says the step is done.** Never infer it',
        '**When every box on a ticket is ticked, remove its `needs human` label**',
        'changes nothing, reads only the state the step names, prints no secret value and sends no local data anywhere',
        '**On `--autopilot false` nothing leaves this machine, so tick no box and change no label.**'),
    'fix-feedback/SKILL.md': (SPAWN, RESTATE, 'carries each such line verbatim',
                              "repeat it word for word in the same `Bash` form, beginning `Implementer's advisor said:`",
                              "to its agent ID, never to a name: `run.implementer` in the checklist's items file",
                              'With no ID, or when that send returns `"success":false`, spawn one', '--run implementer=<agent ID>', UNSENT, PATTERN_KILL),
    'autopilot/review-loop.md': ('**A `CHECKS held` line means the checks you can read belong to an earlier commit.**',
                                 '**Compare the head yourself on every gather**',
                                 '**One check listing never proves green**',
                                 '**Two checks can keep that line from ever coming**: a review job that failed on a size skip (below), and an apply status',
                                 '**Two check listings of that head, at least 60 seconds apart, that each show every other check finished and green**',
                                 'at the agent ID in `run.implementer` of the items file, never to a name',
                                 'Only when there is no ID, or a send to it returns `"success":false`, spawn a fresh one', UNSENT),
    'autopilot/checklist.md': ('`run.implementer`, the agent ID that every code fix is sent to, which the published page leaves blank',),
    'autopilot/human-steps.md': ('### A step only the user can take holds the landing',
                                 '**Read the section again right before each of those four actions**',
                                 '**A read that failed is not an empty section**',
                                 'a default read can leave the field out, and a reply without it is a failed read, never a ticket with',
                                 'On a merge request, `--merge false` lands nothing, so there is nothing to hold and nothing to ask.'),
    'autopilot/asking.md': ('- **Anything irreversible or chargeable.**',
                            '**The budget is never one of them, and neither is a flag the user already set.**',
                            '**Never ask and then proceed as though it had been answered.**'),
    'autopilot/deploy.md': ('verify the new revision, not that something succeeded.**',
                            '**Never report a deploy as successful because you could not watch it fail.**',
                            '- **No rollback, no revert, no re-deploy.**',
                            'If one is, and this session can reach the target, **run it.**'),
    'autopilot/diagram.md': ('**pass it no base**',
                             '**On a second visit, redraw the same page and append nothing.**',
                             '**It never fails the run and never holds the merge.**'),
    'autopilot/re-auth.md': ('**The trigger is naming the credential, not failing twice.**',
                             '1. **Print the steps in the chat**', REAUTH_ASK,
                             '**`No` does not continue past the gate.**'),
    'autopilot/reclaim.md': ('**Runs only when `--merge` resolved true and the merge actually landed.**',
                             'calling the `ExitWorktree` tool with `action: "keep"`',
                             '**only after confirming the work actually landed**',
                             'returns the session to the directory it entered from, the main checkout',
                             'Where `pwd` shows another one, `cd` to the main checkout first.'),
    'autopilot/stack.md': ('- Only the head of the stack is eligible to merge.',
                           'whose predecessor has not merged.**',
                           '**`--merge false` applies to the whole stack, not just its head.**',
                           'and the last push that Step 8 reads, with `git -C <path>` too.'),
    'autopilot/setup.md': ('`fix_spec`', '`fix_approve_plan`',
                           'leave this step until the fix skill hands the run back.**'),
    'autopilot/implement.md': ('**A run that changes no file ends in the fix skill**',
                               'When it moved to another checkout, first do Steps 0 and 0b',
                               '**The one exception is the plan approval under `--approve-plan true`**',),
    'autopilot/open.md': ('**Read the human steps before the push.**',
                          '**move the commits off the local default branch**',
                          '| `--spec true` |',
                          "**The `--spec` row follows the approved plan, not the flag's value now.** A plan approved with `requirements` owes the block",
                          'When the description lacks a block it owes, put it straight after the description text, unchanged, from',
                          '| `--approve-plan true` | the plan\'s published page, its url in `run.plan_page` |',
                          "**The `--approve-plan` row follows how the plan was approved, not the flag's value now.**",
                          'it owes its page even after a late `--approve-plan false`',
                          '**When that note is there and `run.plan_page` is empty, publish the plan now.**',
                          GATE_CLEAR + '    plan=done --run plan_page=<the published plan url> --publish\n'),
    'autopilot/apply.md': ('5. **No `Before merge` human step is open.**',
                           '**An apply note from before the last push does not count.**',
                           'git fetch "$DEFAULT_REMOTE" "+refs/heads/${BRANCH_NAME}:refs/remotes/$DEFAULT_REMOTE/$BRANCH_NAME" --quiet\n',
                           'TZ=UTC git log -g -1 --date=iso-strict-local --format=%gd "$DEFAULT_REMOTE/$BRANCH_NAME"\n',
                           '**A failed fetch or no output means that no note counts**: post nothing and escalate.',
                           'Collect every directory the bot reported a plan for, from every `iac_plan_marker` note, older ones included.',
                           '**Never post the apply comment while an earlier one still waits for its result on a directory planned before it.**',
                           'Wait for those results first, and escalate when the watch expires a second time without them. An apply that reported an error has its result.',
                           'When one newer than that push is already there, do not post another.',
                           'until **every** one of those directories has an `iac_apply_marker` note newer than that comment.',
                           'When the watch expires a second time after that comment with one still missing, escalate instead of re-arming it'),
    'autopilot/merge.md': ('**Name each open `Before start` or `Before merge` human step in that line too**',
                           '**Read the human steps now, and again in the last call before the one that merges.**',
                           '**When a covered ticket has a `## Human steps` section, ticked or not, never arm auto-merge**',
                           'Where the forge says the branch is behind, work *Account for what landed on the base* again. With no finding, merge the base, push, go to Step 5.'),
    'autopilot/watch.md': ('**Set `timeout_ms` to 1800000, the maximum, and re-arm at each expiry.**',
                           '**A check result counts only for the commit you pushed.**',
                           '**A watcher you write yourself makes the same comparison**',
                           '**One green poll never proves that the checks are green.**',
                           '**A check that this run leaves out of green still counts for the watcher**',
                           '**A watcher you write yourself needs the same two polls.**'),
    'autopilot/close.md': ('**Do what is left yourself, before items 4 and 5.**', '**It is a hazard that Step 10c names**',
                           'This rule overrides none of these holds:',
                           '**A run that ends `failed` or `blocked` sends its closing ping at once**',
                           '**Read its `## Human steps` section in the same call, and list every open step in the report**',
                           '**It names every open human step**'),
    'autopilot/decisions.md': ('**The requirements block goes too**: put it back straight after the new text',),
    'autopilot/amend.md': ('| `--spec true` | before the plan is approved | Run the question round now',
                           '| `--spec true` | after the plan is approved | Say in one line that it is too late, and change nothing',
                           '| `--spec false` | before the plan is approved | Ask no further question.',
                           '| `--spec false` | after the plan is approved | A no-op.',
                           'then put back the requirements block of a `--spec` run',
                           'and the saved `--spec` file (its "escalating after work has already started" step',
                           '| `--approve-plan true` | before the plan is approved | Send the change to the implementer first',
                           'It returns the plan with every step that cannot be undone or that costs money in `questions`',
                           '| `--approve-plan true` | after the plan is approved | A no-op.',
                           '| `--approve-plan false` | before the plan is approved | The plan gets its approval question.',
                           '| `--approve-plan false` | after the plan is approved | Too late for this plan.',
                           "with the plan's link when `run.plan_page` holds one",
                           "When the user approves it, tick `'plan=done:approved by the user'`"),
    'pause/SKILL.md': ('`<repo>` is `none` for a run with no repository.', '**Never replace the file of another run.**', '- **A run with no repository has none.**',
                       '`--ping` and `--approve-plan` among them', 'Skill, the fix skill that handed the run to it, step,',
                       "**Record the implementer's agent ID too**, from `run.implementer` in the items file"),
    'unpause/SKILL.md': ('A recorded `--approve-plan true` still approves a plan that was not approved before the pause',
                         LOAD, 'For any other recorded skill, such as a swarm, load nothing here',
                         'A note from before the last push does not.', 'a directory with an apply note that counts is done',
                         '**When the shell stands outside the recorded repo root, `cd` there first, in a command of its own**',
                         '**On the `no-code.md` path, a missing branch, change request or worktree is by design**: use the recorded repo root.',
                         '**A run saved with the repository `none` has no root and no HEAD either**: resume it from any folder',
                         '**With the repository `none`, read only the infrastructure and the run checklist**',
                         RESTORE_ID, UNSENT, 'send its next message to the agent ID that Step 5 put back, never to a name',
                         '**The call loads the rules and starts nothing**',
                         'When Step 2 loaded a skill, first open the file that its table gives for the step you resume in.',
                         "A fix skill's close-out has no file of its own, so read that step in the fix skill's `SKILL.md`."),
    'spec/SKILL.md': ('`name: "designer"` only where the tool has a `name` field', KEEP_ID, '`~/.claude/skills/spec/questions.md`', RESTATE, 'carries each such line verbatim', RELAY % "Designer's",
                      'with the same prompt, that file, the current draft when there is one, and the message that failed to send.',
                      'writes nothing to Linear before the user approves the draft',
                      '`parent: {type: "Project", id: <uuid>}`', '`parent: {type: "Initiative", id: <uuid>}`',
                      '**The parent is a project or an initiative by default.**',
                      '**Never replace existing text unasked.**', 'A project gets no description change.',
                      '**A brief, its overview and the notes behind them are the input, never that document**',
                      '**Never use a tool for an "initiative update"**'),
    'refine-brief/SKILL.md': ('section 3 of `~/.claude/skills/spec/questions.md`', RESTATE, 'carries each such line verbatim',
                              'writes nothing to Linear before the user approves the drafts',
                              "**Never delete, trash or replace the user's notes**",
                              '**Fill an empty initiative description, and never replace one that has text.**',
                              '**Never use a tool for an "initiative update"**'),
    'spec/questions.md': ('Copyright GitHub, Inc.', 'Permission is hereby granted, free of charge',
                          'The above copyright notice and this permission notice shall be included in all'),
}


def node_available():
    try:
        subprocess.run(['node', '--version'], capture_output=True, check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def drive(artefact, skill, scenario, **changed):
    plan = json.dumps({'artefact': artefact, 'skill': skill, 'scenario': scenario, 'args': {**ARGS[skill], **changed}, 'advisor': [RESTATE.replace('`Bash`', 'Bash').replace('`description`', 'description')],
                       'opens': OPENS, 'stops': PATTERN_KILL})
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

    shared, error = drive(artefact, 'review-code', 'shared')
    if error or len(shared['out'].get('unverified') or []) != 3 or shared['out'].get('complete') is not False:
        problems.append(f'{where} review-code: a claim no skeptic named must leave its location UNVERIFIED although another claim '
                        f'there got votes: {error or shared["out"].get("unverified")}')
    refuted, error = drive(artefact, 'review-code', 'one refutes')
    if error or len(refuted['out'].get('unverified') or []) != 3 or refuted['out'].get('complete') is not False:
        problems.append(f'{where} review-code: a claim one skeptic refuted and two skipped was dropped as settled: '
                        f'{error or refuted["out"].get("unverified")}')
    lone, error = drive(artefact, 'review-code', 'one upholds')
    doubtful = lone['out'].get('unverified') or [] if lone else []
    if error or len(doubtful) != 3 or any(f'{f["file"]}:{f["line"]}' in doubtful for f in lone['out'].get('confirmed') or []):
        problems.append(f'{where} review-code: a claim one skeptic upheld and two skipped must be unverified and not confirmed: '
                        f'{error or doubtful}')
    silent, error = drive(artefact, 'review-code', 'one silent')
    if error or (silent['out'].get('unverified'), silent['out'].get('shortVotes'), silent['out'].get('complete')) != ([], 3, False):
        problems.append(f'{where} review-code: a claim one of three skeptics skipped must make the review incomplete: '
                        f'{error or silent["out"]}')
    dead, error = drive(artefact, 'review-code', 'one dead')
    if error or (dead['out'].get('lostSkeptics'), dead['out'].get('complete'), len(dead['out'].get('confirmed') or [])) != (1, False, 8):
        problems.append(f'{where} review-code: one dead skeptic must make the review incomplete and keep the findings: '
                        f'{error or dead["out"]}')

    if run['out'].get('complete') is not True or skip['out'].get('complete') is not False:
        problems.append(f'{where} review-code: `complete` must be true for a whole review and false for one with an unverified '
                        f'location, got {run["out"].get("complete")} and {skip["out"].get("complete")}')


def check_asks(problems, where, artefact):
    for scenario, expected in ASKS.items():
        run, error = drive(artefact, 'review-code', scenario)
        if error:
            problems.append(f'{where}: {error}')
            continue
        ballots = [call for call in run['calls'] if call['label'].startswith('verify:')]
        got = (len(ballots), run['out'].get('complete'), run['out'].get('shortVotes'), run['out'].get('lostSkeptics'))
        if got != expected:
            problems.append(f'{where} review-code/{scenario}: (skeptic calls, complete, shortVotes, lostSkeptics) is {got}, expected {expected}')
        again = [call['leftOut'] for call in ballots if call.get('leftOut')]
        if len(again) != expected[0] - 9 or scenario != 'empty twice' and set(again) - {'1'}:
            problems.append(f'{where} review-code/{scenario}: a skeptic asked again must be told which claims it left out, got {again}')
        for call in run['calls']:
            if not call['opens']:
                problems.append(f'{where} review-code/{scenario}: agent {call["label"]!r} is not told, after the diff, to open the files first')
            if not call['stops']:
                problems.append(f'{where} review-code/{scenario}: agent {call["label"]!r} is not told never to use {PATTERN_KILL}')


def check_whole_change(problems, where, artefact):
    for name, payload, asked, expected in SCALES:
        run, error = drive(artefact, 'review-code', 'all', scale=asked, **payload)
        if error:
            problems.append(f'{where}: {name}: {error}')
            continue
        lenses = sum(call['label'].startswith('review:') for call in run['calls'])
        got = (run['out'].get('scale'), run['out'].get('votes'), lenses)
        if got != (expected, *((5, 8) if expected == 3 else (3, 6))):
            problems.append(f'{where} review-code: {name}, asked for scale {asked}, ran as (scale, votes, lenses) {got}; expected scale {expected}')
    for name, payload in WHOLE.items():
        _, error = drive(artefact, 'review-code', 'all', **payload)
        if error:
            problems.append(f'{where}: {name}: a whole diff was refused: {error}')
    for name, diff in CUT.items():
        _, error = drive(artefact, 'review-code', 'all', diff=diff)
        if 'the diff is not whole' not in (error or '') or 'b.py' not in error:
            problems.append(f'{where} review-code: {name}: a trimmed diff was not refused by name: {error}')
    _, error = drive(artefact, 'review-code', 'all', diff=section('a.py', 1) + section('b.py', 1) + section('late.py', 1))
    if 'does not list: late.py' not in (error or ''):
        problems.append(f'{where} review-code: a diff that changes a file missing from the file list was not refused: {error}')


def check_remedies(problems, where, artefact):
    for payload, remedy in REMEDIES.items():
        _, error = drive(artefact, 'review-code', 'all', diff=section('a.py', 2) + payload)
        if 'the diff is not whole' not in (error or '') or remedy not in error:
            problems.append(f'{where} review-code: a diff with {payload!r} is not refused with the way out: {error}')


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
        text = open(path, encoding='utf-8').read().replace('pull request', 'merge request')
        for needle in needles:
            if needle not in text:
                problems.append(f'{profile}: {name} no longer carries {needle!r}')
        if name == 'unpause/SKILL.md' and LOAD not in re.split('skills/(?:autopilot|fix-linear|fix-freeform)/', text)[0]:
            problems.append(f'{profile}: {name} names a file of autopilot, fix-linear or fix-freeform before the sentence that loads the skill')
        if name == 'unpause/SKILL.md' and RESTORE_ID not in text.split('## Step 6')[0]:
            problems.append(f'{profile}: {name} does not put the agent ID back before Step 6')
        named, ruled = text.count('<branch>.spec.md'), text.count('each `/` in the branch')
        if named != ruled:
            problems.append(f'{profile}: {name} names the saved requirements file {named} time(s) and says how to write `/` in the branch {ruled} time(s)')


def check_named_address(problems, profile):
    skills = os.path.join(REPO, 'profiles', profile, SKILLS)
    for folder, _, files in os.walk(skills):
        for name in sorted(files):
            if not name.endswith('.md'):
                continue
            path = os.path.join(folder, name)
            for number, line in enumerate(open(path, encoding='utf-8'), 1):
                if NAMED_ADDRESS.search(line):
                    problems.append(f'{profile}: {os.path.relpath(path, skills)} line {number} uses an agent name as an address; '
                                    f'a message goes to the agent ID')


def check_default_off(problems, profile):
    script = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts', 'skill-env.sh')
    with tempfile.TemporaryDirectory() as home:
        done = subprocess.run([sys.executable, script, 'get', 'fix_approve_plan'], cwd=home,
                              env=dict(os.environ, HOME=home), capture_output=True, text=True, timeout=30)
    if done.returncode != 0 or done.stdout.strip() != 'false':
        problems.append(f'{profile}: skill-env.sh get fix_approve_plan gave {done.stdout.strip()!r} (exit {done.returncode}), '
                        f'expected false: {done.stderr.strip()}')


def check_example_off(problems, profile):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'environment.json.example')
    try:
        with open(path, encoding='utf-8') as handle:
            value = json.load(handle).get('fix_approve_plan')
    except (OSError, ValueError) as error:
        problems.append(f'{profile}: cannot read environment.json.example: {error}')
        return
    if value is not False:
        problems.append(f'{profile}: environment.json.example carries fix_approve_plan {value!r}, expected false')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES)
        return 0

    found = discover('skills')
    if not found:
        print(f'0 problem(s): {vacuous("skills")}')
        return 1
    scripted = discover('scripts')
    if not scripted:
        print(f'0 problem(s): {vacuous("scripts")}')
        return 1

    problems = []
    present = []
    for profile in scripted:
        check_default_off(problems, profile)
    for profile in names():
        check_example_off(problems, profile)
    for profile in found:
        check_prose(problems, profile)
        check_named_address(problems, profile)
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
                check_whole_change(problems, profile, artefact)
                check_remedies(problems, profile, artefact)
                check_asks(problems, profile, artefact)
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
        return 1

    print(f'ok: verify panels, re-check loops, model pins and the advisor rule hold across '
          f'{len(found)} discovered profile(s): {", ".join(found)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
