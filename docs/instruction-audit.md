# Instruction-file audit

Audit of the skill files, `CLAUDE.md` files and `AGENTS.md` files at commit `ce68a03`
(3 Dec 2026). It changes no instruction file. Line numbers refer to the `work_darwin`
copies unless a path says otherwise. Token figures are estimates at 4 bytes per token.

## Read this first: recent editor sessions skip the root `CLAUDE.md`

Instruction records in local transcripts, Demeter sessions since 30 Nov 2026:

| Session start | Claude Code | Root `CLAUDE.md` loaded |
|---|---|---|
| VS Code, repository root, 30 Nov | 2.1.277 | Yes |
| VS Code, repository root, 2 to 4 Dec (13 sessions, including this audit) | 2.1.332 to 2.1.336 | **No** |
| VS Code, inside a worktree, 3 Dec (1 session) | 2.1.334 | Yes, the worktree copy |
| CLI, repository root, 2 Dec (2 sessions) | 2.1.332 | Yes |

The profile `CLAUDE.md` loaded in all of them. The first session without the root file
started before the trim (`a938a05`) was committed, so the commit did not start this.
**The cause is not known.** The Claude Code upgrade falls in the same window, which is
a correlation only.

So the trim cannot be judged from VS Code sessions started in the repository root: its
rules were not in their context. To confirm, run `/memory` in a new VS Code session
there, then in a CLI session.

## Recommended order

| PR | Change | Main gain | Risk |
|---|---|---|---|
| 0 | Find why VS Code skips the root `CLAUDE.md` | Its rules apply again | Low |
| 1 | Fix the wrong and contradictory instructions below | Quality, not size | Low |
| 2 | Trim `autopilot`, the fix skill and `ping` without checker edits | About 51 KB, 12% of a fix run | Low to medium |
| 3 | Cut `skills/AGENTS.md` and `hooks/AGENTS.md` to rules plus an index | The rules there become readable | Low for skill runs; an editor can miss history |
| 4 | Move their rare-path text into separate files, with checker edits | About 117 KB in total with PR 2, 28% | Medium to high |
| 5 | Move the inline scripts of `review-kludge` and `docs-humanize` into `workflow.js` | 80 KB per load and again per launch, on rarely loaded skills | Medium: three checkers and `workflow-resume` change too |
| 6 | Tidy both `CLAUDE.md` levels and the skill descriptions | A few KB per session | Low |

Percentages are of the 422 KB default run below. Trimming `changes-description` and
`fix-feedback` too raises PR 2 to about 17% and PRs 2 and 4 to about 33%.

Do one PR per row. A drop in quality can then be traced to one change.

Section tables, line ranges, rewrite examples and the wording each checker pins:
[autopilot](instruction-audit/autopilot.md),
[fix skills and ping](instruction-audit/fix-skills.md),
[swarm skills](instruction-audit/swarm-skills.md),
[other skills](instruction-audit/other-skills.md),
[AGENTS.md](instruction-audit/agents-md.md),
[CLAUDE.md](instruction-audit/claude-md.md).

## What loads, and what it costs

Home profile. A skill loads whole each time it is invoked.

| When | File | Bytes | Tokens |
|---|---|---|---|
| Every session | profile `.claude/CLAUDE.md` | 11,932 | 3k |
| Every session | skill descriptions | about 5,300 | 1.3k |
| Demeter sessions, except the VS Code case above | root [CLAUDE.md](../CLAUDE.md) | 78,207 | 20k |
| Default `fix-freeform` run | `fix-freeform` | 94,881 | 24k |
| | `ping` | 18,994 | 5k |
| | `commit-msg` | 3,142 | 1k |
| | `changes-description` | 35,046 | 9k |
| | `autopilot` | 216,359 | 54k |
| | `fix-feedback`, when there is review feedback | 53,702 | 13k |
| | **Total** | **422,124** | **106k** |

[CLAUDE.md line 120](../CLAUDE.md) orders a read of `README.md` and `AGENTS.md` in the
target directory and every parent. Claude Code does not load `AGENTS.md` by itself here.

| Area of work | Bytes ordered read, beyond root `CLAUDE.md` |
|---|---|
| A skill | 375,857 |
| Hooks | 181,780 |
| `shell/` | 121,611 |
| `git/` (smallest) | 89,768 |
| Any area: the root `README.md` alone | 87,962 |

`skills/AGENTS.md` is 275 KB. The Read tool refuses it as one read (limit 256 KB).

### How often it loads

Local transcripts on one machine (home profile), 3 Jul to 4 Dec 2026. Loads are `Skill` calls plus typed commands, with
duplicates removed. The transcript store holds many copies, so raw counts are useless.
The last column multiplies loads by today's size. Treat it as a ranking, not a bill.

| Skill | Loads | Loads x size |
|---|---|---|
| `autopilot` | 188 | 41 MB |
| `fix-linear` | 153 | 16 MB |
| `changes-description` | 166 | 5.8 MB |
| `fix-feedback` | 98 | 5.3 MB |
| `ping` | 243 | 4.6 MB |
| `fix-freeform` | 42 | 4.0 MB |
| `review-code` | 70 | 3.5 MB |
| `review-kludge` | 17 | 0.6 MB |

A default `fix-linear` run is about 9 KB larger than the `fix-freeform` run above.

`AGENTS.md` reads are rare. Main sessions made no `Read` call on `skills/AGENTS.md`, and
subagents made 4. Reads through shell commands were not counted. The line 120 order
appears to be mostly not followed, so a rule that lives only there may never arrive.

## 1. Fix these first

Tightening contradictory text hides the contradiction. "Checked" means the lines were
read a second time. "Reported" means one audit pass found it.

| Where | Problem | Status |
|---|---|---|
| `fix-freeform` 559, 567; `fix-linear` 675; `autopilot` 447, 510, 795, 1166 | On `--branch default` with autopilot, each side says the other runs the diagram and the review. Only the flag checkpoint in `autopilot` Step 4 tells the run to produce a missing one. | Checked |
| `fix-freeform` 539, 589; `fix-linear` 655, 679; `autopilot` 449 | The fix skill commits only when asked, yet says commits exist at hand-off. `autopilot` Step 2 then commits. | Checked |
| `fix-linear` 118 | `TICKET_ID` is the whole `$ARGUMENTS`, so flags become part of the ID. | Checked |
| `fix-linear` 472, 493 | Mentions entering plan mode. Line 509 forbids it. | Checked |
| `fix-freeform` 595 | Points to a "Delegation" section that does not exist. | Checked |
| `fix-freeform` 99, 101; `fix-linear` 92, 94; `ping` 136 | Says an unarmed session sends nothing, and that the turn-length floor applies after arming. `notify.py` does neither. | Checked |
| `autopilot` 749 vs 718 | "A push revokes the approval" against "never a given". The checker only reads around 718. | Checked |
| `autopilot` 721, 756 | Escalation points at Step 10 (stacked changes). It is in Step 11. | Checked |
| `autopilot` 49 vs 51; 379 | Two lead-ins for the same rule list. "Three fields" introduces four. | Checked |
| `autopilot` 635, 914 (work copies) | Prefers `watch.sh`, which calls only GitHub. Names `pr-reviews` subcommands the GitLab adapter lacks. | Checked |
| `autopilot` 677, 576; 10 and 263 | A wrong claim about Step 1, a stale "not measured", and defaults stated against line 27. | Reported |
| `skills/AGENTS.md` 20, 21, 127 | Wrong fix-skill defaults. | Reported |
| `skills/AGENTS.md` 9-30, 48, 52 | Table lacks four skills; stale worktree cleanup and subcommand list. | Reported |
| `hooks/AGENTS.md` 36; `tools/AGENTS.md` 140; `shell/AGENTS.md` 114 | Transform damage ("`PR`, `PR`"), a stale count, a self-reference. | Reported |
| root `CLAUDE.md` 258 | Cites autopilot Rule 6 where it means Rule 7. Its quota text points at a file without it. | Reported |
| `fix-feedback` 134 vs 146 | Step 2c is "not uniformly skipped" and "never applies" in Mode B. | Checked |
| `fix-feedback` 316, 385, 433, 494, 508 | Stale step references and a path that is not in this repo. | Reported |
| `workflow-resume` description | Names a "resume skill". The caller is `unpause`. | Checked |
| `docs-humanize` 59, 1224 | "23-agent". The script runs 21 by default. | Reported |
| `changes-description` 80, 102 | Incomplete flag list; stale guard claim. | Reported |
| `changes-diagram` 27-126 | Shell variables are read in later commands, where they are empty. | Reported |
| `security-audit` 29, 90 | `--dry-run` contradicts itself; three helper scripts are never referenced. | Reported |
| `plan-initiative` 298; `reflect-week` 138, 343; `commit-msg` 108; `reflect-peer` | Wrong field name, old page IDs, a missing rule number, a `/commit` that does not exist, no drafting step. | Reported |
| `pause` 71; `unpause` 72, 123; `changes-branch` 21, 67 | Wrong ignore claim, ambiguous step, miscount, commands its own text says are refused. | Reported |

## 2. `AGENTS.md` files

| File | Bytes | Incident history (estimate) | Leaves the ordered read |
|---|---|---|---|
| `skills/AGENTS.md` | 275,520 | 93%, from line 163 | about 253 KB |
| `hooks/AGENTS.md` | 81,443 | at least 84% | about 77 KB |
| `shell/AGENTS.md` | 33,649 | 81% | about 27 KB |
| `profiles/AGENTS.md` | 12,375 | 80% | about 10 KB |
| `tools/AGENTS.md` | 14,359 | 55% | about 8 KB |

The share is the bytes after each file's own rationale heading. Some rules sit inside
that history and must be lifted out, so this is an edit, not a deletion.

1. Keep the current-shape rules. Replace each history section with one line:
   "Before you change X, read `docs/…`".
2. Keep one copy of the history under `docs/`, not one per profile. About a quarter of
   `skills/AGENTS.md` already retells [conventions-rationale.md](conventions-rationale.md).
3. Delete the skills table. The session already lists the skills.
4. Drop the root `README.md` from the line 120 order, after you move any fact agents
   need.
5. Add a size check. The `CLAUDE.md` budget pushes text into `AGENTS.md`, which has none.
6. 124 `→` pointers in `CLAUDE.md` name an `AGENTS.md`. Repoint them in the same PR. No
   check reads what a pointer's target says.

Example: rewriting `tools/AGENTS.md` line 128 takes it from 2,797 B to 487 B with no rule
lost.

## 3. Skills

Savings are bytes per loaded copy. "Conservative" needs no checker edit. "Aggressive"
adds checker edits and separate files. Most figures are projections from a few measured
rewrites.

| Skill | Bytes | Conservative | Aggressive |
|---|---|---|---|
| `autopilot` | 216,433 | 22 KB | 73 KB |
| `fix-linear` | 101,438 | 32 KB | 46 KB |
| `fix-freeform` | 92,599 | 24 KB | 37 KB |
| `ping` | 18,983 | 5 KB | 7 KB |
| `docs-humanize`, `review-code`, `review-kludge`, `changes-description`, `changes-diagram`, `security-audit` | 232,657 | 44 KB | 130 KB |
| 14 others, including `fix-feedback` | 197,306 | about 25 KB | not estimated |

### Largest targets

| Target | Bytes | Action |
|---|---|---|
| `docs-humanize` 108-1141, inline script | 63,249 | Move to `workflow.js` |
| `review-kludge` 101-365, inline script | 16,590 | Move to `workflow.js` |
| `autopilot` 948-1000, merge queue | 13,845 | Separate file. `merge_claim_label` is empty on work, so it never runs there. Keep "release on failure" and "merge directly where the mutex was taken" inline |
| `autopilot` 1193-1213, Important Rules | 10,574 | Each restates a step. Shorten to pointers; keep the pinned Rules 13 and 18 |
| `autopilot`, unpinned history paragraphs | about 10,000 | Move to `docs/` |
| `fix-freeform` 393-456 and `fix-linear` plan gate | about 12,500 each | A tested rewrite took a 6,350 B block to 1,763 B |
| `fix-freeform` 320-336 and `fix-linear` 331-348, isolation-guard list | about 8,500 each | Reduce to refusal and remedy pairs. Checker-pinned |
| `autopilot` 530-576, multi-ticket linking | 5,576 | Separate file. Checker-pinned |
| `review-kludge` 385-404, fallback without Workflow | 5,802 | Separate file |
| `review-code` 356-379, three named traps | 4,073 | Separate file, with each trigger named |
| Four copies of the `wfwatch` step | 7,090 | About 500 B each |
| `fix-freeform` 307-319 and its `fix-linear` twin, in home | about 2,200 each | Work-only text. Wrap in `profile-only: work`, and reword the re-auth line that cites it |
| `ping` 145-156 | 1,968 | A tested rewrite is 484 B |

`fix-freeform` and `fix-linear` share about 70% of their paragraphs. A run loads one of
them, so merging saves no context, but it stops them drifting apart. `fix-linear` and
`autopilot` do load together and repeat about 10 KB (commit step and re-auth gate).

14 of 24 skills have no `description`, so the session index shows only a title. Add one
only where a skill is missed. `autopilot`'s 994 B description can drop to about 376 B.

## 4. `CLAUDE.md` files

### Did the last trim (`a938a05`) lose rules?

No old Conventions bullet was deleted outright: all 162 are verbatim in
[conventions-rationale.md](conventions-rationale.md). Some rules left the auto-loaded
file.

- About 52 rules now exist only behind a `→` pointer. Examples: work `fix_merge` defaults
  to `false`; use `Part of` for contributing tickets.
- Four pointers lead to a file that lacks the dropped detail: lines 237, 308, 309, 310.
- Line 246, "Never exempt whole files", is now broader than its own checker.
- Line 245 names only `slice_at` copies. The same logic also exists under other names.
- Line 215 drops the two approved fallbacks to the credential rule. The pointer keeps
  them.

All 440 pointer targets exist. The effect on agent behaviour is **not measured**.

### What is left to cut

- Root: 35 bold headings over 90 characters read as incident titles (4,023 B). The quota
  rule appears three times (lines 258, 330, 331). It has grown 1,904 B since the trim.
- Profile: it says to keep history out of `CLAUDE.md`, but holds some at lines 102-110 and
  149-156. The scoped-variant section (2,743 B) matters only in Demeter yet loads in every
  repo. A checker pins it.

## 5. How to trim without losing quality

**Sort each passage.**

| Class | Action |
|---|---|
| Rule, command, exact error string, worked example | Keep |
| One clause of "why" that stops an agent arguing past a rule | Keep |
| Incident story or measurement | Move to `docs/`, link it |
| Restated rule | Keep the copy at the step that uses it |
| Rare path | Separate file, with its trigger named exactly |

Keep inline: the plan gate, the re-auth gate, the staging and signing bans, the
Terraform escalation, the base check and every merge hold.

**Gate each PR.**

1. Run `tests/run-all.sh` first. All 44 pass in a clean checkout of this audit's branch.
   An uncommitted change to a profile `settings.json` fails `check-transform-derive.py`.
2. List every sentence with never, always, must, do not or refuse, before and after.
   Account for each one that disappeared.
3. Read the `rules` output of each checker that pins the file. About 20 scripts under
   `tests/` name `SKILL.md`. Do not weaken a pin to make a cut fit.
4. Edit `work_darwin`, copy to `work_linux`, derive home. Hand-edit the home copies of
   `fix-feedback` and `skills/AGENTS.md`.

**Measure behaviour.** Count these in transcripts for the same number of runs before and
after each PR. Treat any rise as a regression.

- fix runs with no approved plan before the first edit
- `git add -A`, `git add .`, `commit -a` or a signing override
- `EnterPlanMode` calls inside fix runs
- turns ended with the run checklist stale
- directory-scoped skill variants invoked
- runs where you had to repeat or correct an instruction

The `CLAUDE.md` trim is two days old, so there is not yet enough data after it. Count only
sessions that loaded the root file.

## Limits

- No rewrite here has been tried on a live run.
- Swarm prompts inside `workflow.js` and the `security-audit` stage files were not audited.
- Home copies were compared for the main differences, not read line by line.
- The 52 moved rules were compared in one pass; four were read a second time.
