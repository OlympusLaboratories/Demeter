> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# Swarm-skill verbosity audit (profiles/larrabeedylan_work_darwin/.claude/skills)
Bytes measured with a section/line-range script (UTF-8, newline counted). "Save" is an estimate: measured span × the kept ratio of the 3 measured rewrites in §2 (0.29–0.38 kept), unless marked "measured". Every edit must land in all 3 profile copies (`profiles/check-transform.py`).
## 1. Per file
**docs-humanize/SKILL.md — 83,869 B, 1,229 lines. Inline script 63,249 B (lines 108–1141) = 75% of the file; prose 19,401 B.**
| section | lines | bytes | class | save |
|---|---|---|---|---|
| Step 2 inline `js` fence | 108–1141 | 63,249 | MOVE to `workflow.js` (needs checker edits, §4) | 63,249 per load + 63,249 re-emitted per launch |
| Intro (persona roster, ledger pitch) | 6–11 | 1,289 | TIGHTEN | ~640 |
| Who reads this | 32–42 | 1,620 | TIGHTEN (rationale for the swarm, not for the launcher) | ~810 |
| `repoRoot` + scriptPath ban | 98–106 | 1,355 | TIGHTEN | 840 measured |
| Step 2b wfwatch | 1143–1158 | 1,169 | DUPLICATE (same block in 3 sibling skills) | ~820 |
| Step 3 result rules | 1159–1193 | 3,678 | TIGHTEN (1190 repeats 1187) | ~900 |
| Important Rules | 1217–1229 | 1,800 | DUPLICATE (rule 2 = 40–41, rule 4 = Step 4, rule 6 = line 30) | ~900 |
| "23-agent" | 59, 1224 | — | FIX | — |
| KEEP remainder | — | 9,709 | KEEP | — |

**review-code/SKILL.md — 49,869 B, 481 lines. No inline script (already `workflow.js`, 14,669 B). Fenced 3,059 B.**
| section | lines | bytes | class | save |
|---|---|---|---|---|
| Step 0 guard measurement history | 66–79 | 1,336 | MOVE, keep pinned phrases | ~900 |
| Huge diff + profile-copy collapse | 128–136 | 4,426 | TIGHTEN within pins (near-verbatim in changes-description 106–114) | ~1,770 |
| `--path-format=absolute` history | 151 | 527 | MOVE | ~330 |
| Out-of-repo worktree blockquotes | 195–220 | 2,209 | MOVE, keep pinned phrases | ~1,600 |
| workflow.js barrier rationale ("you never need to read it") | 306 | 1,609 | MOVE to workflow.js header / docs | ~1,400 |
| scriptPath vs snapshot | 308–321 | 2,440 | DUPLICATE of changes-description 190–203 (2,456) | ~1,700 |
| Step 3b wfwatch | 323–338 | 1,720 | DUPLICATE | 1,207 measured |
| IaC / sibling-repo / contradiction traps | 356–379 | 4,073 | ONDEMAND (fires only on the named tell) | ~3,500 |
| "hard stop" narrative | 383–403 | 1,522 | TIGHTEN (repeats Rule 3) | ~900 |
| Incoming Steps 4b + 5 | 405–458 | 5,505 | ONDEMAND, pinned (§4) | 5,505 aggressive only |
| Important Rules | 467–481 | 2,993 | DUPLICATE of Steps 4/1b/5/6 | ~1,800 |
| KEEP remainder | — | 21,509 | KEEP | — |

**review-kludge/SKILL.md — 37,709 B, 448 lines. Inline script 16,590 B (lines 101–365) = 44%.**
| section | lines | bytes | class | save |
|---|---|---|---|---|
| Inline `js` fence | 101–365 | 16,590 | MOVE to `workflow.js` | 16,590 per load + per launch |
| Preflight + Step 3c Agent fallback | 16, 385–404 | 5,802 | ONDEMAND (fires only without Workflow tool) | ~5,300 |
| Step 1 deleted-block note | 22–31 | 1,018 | TIGHTEN, pinned phrases kept | 723 measured |
| `repoRoot` paragraph | 91 | 634 | DUPLICATE of docs-humanize 104 | ~400 |
| Batched-panel rationale + inline rule | 95–99 | 1,269 | MOVE | ~700 |
| Step 3b wfwatch (+ Patterns silence) | 367–384 | 2,259 | DUPLICATE; keep 1 line on Patterns | ~1,500 |
| Step 4 per-field notes | 420–428 | 2,533 | TIGHTEN | ~1,000 |
| KEEP remainder | — | 7,604 | KEEP | — |

**changes-description/SKILL.md — 35,047 B, 284 lines. No inline script (`workflow.js` 53,501 B; `measure.py` 1,893 B).**
| section | lines | bytes | class | save |
|---|---|---|---|---|
| `--one-shot` / `--inline` rationale | 20–42 | 3,074 | TIGHTEN (913-word anecdote at 24 and 38) | ~1,500 |
| Who reads this | 43–50 | 1,475 | TIGHTEN | ~590 |
| Guard narrative | 102 | 824 | FIX + TIGHTEN | ~600 |
| Byte trigger + profile collapse | 106–114 | 3,883 | TIGHTEN within pins | ~1,550 |
| measure.py guard history | 157–161 | 1,602 | MOVE | ~1,200 |
| scriptPath vs snapshot | 190–203 | 2,456 | DUPLICATE (review-code 308–321) | ~1,700 |
| Step 2b wfwatch | 205–222 | 1,942 | DUPLICATE | ~1,360 |
| Important Rules | 272–284 | 2,511 | DUPLICATE of 20–42, 237–258 | ~1,500 |
| KEEP remainder | — | 17,280 | KEEP | — |

**changes-diagram/SKILL.md — 16,307 B. Other files: build_changes_graph.py 31,126; template.html 41,506; render_page.py 332.**
| section | lines | bytes | class | save |
|---|---|---|---|---|
| Post-merge base + worktree | 44–64 | 2,219 | ONDEMAND (fires only after merge) | ~2,000 |
| `--py-root` derivation detail | 83 | 762 | MOVE (describes script internals) | ~210 |
| `--folder` portability history | 147–155 | 754 | MOVE | ~300 |
| Reach note | 179–185 | 1,260 | TIGHTEN | ~760 |
| Limitations | 195–204 | 1,800 | TIGHTEN | ~540 |
| Shell variables across fences | 25–29, 71–115, 126 | — | FIX | — |
| KEEP remainder | — | 9,512 | KEEP | — |

**security-audit/SKILL.md — 9,856 B. Already ONDEMAND by design.** Other files: stages/ 9 files 81,312 B (stage5 20,267 largest); methodology/ 11 files 74,074 B; templates/ 10 files 17,846 B; scripts/ 5 files 8,960 B.
| section | lines | bytes | class | save |
|---|---|---|---|---|
| Layout tree + init prose, Orchestration step 2 | 31–52, 90 | 1,295 | DUPLICATE of `resources/scripts/init_audit.sh` | ~800 |
| Unreferenced scripts; `--dry-run` | 29, 90, 104, 78 | — | FIX | — |
| KEEP remainder | — | 8,561 | KEEP | — |
## 2. Eight highest-value findings
1. **docs-humanize inline script, 63,249 B** (SKILL.md:108–1141). The skill loads it, then the agent re-emits it as `script` on every launch. A set of N documents is N launches (line 30). Extraction is feasible: review-code and changes-description already did it (`check-workflow-scripts.py` SKILLS list).
2. **review-kludge inline script, 16,590 B** (SKILL.md:101–365). Same mechanism and fix.
3. **review-kludge Step 3c fallback, 5,802 B** (16, 385–404) loads on every run but fires only when `Workflow` is missing. Replace with one line: "If `select:Workflow` finds nothing, Read `fallback.md`".
4. **review-code Step 4 traps, 4,073 B** (356–379): IaC applied-state, stale sibling repo, contradictory findings. Each has an explicit tell, so ONDEMAND fits. Unpinned.
5. **wfwatch block duplicated 4×, 7,090 B total** (humanize 1143–1158, review-code 323–338, kludge 367–384, changes-description 205–222). Rewrite to ~513 B each.
6. **scriptPath/snapshot essay duplicated, 4,896 B** (review-code 308–321, changes-description 190–203). The checker pins only `content-addressed over each agent`. ~700 B each covers it.
7. **Measured-history narrative in prose the agent executes**: review-code 66–79, 151, 195–220; changes-description 102, 157–161; changes-diagram 147–155 (~7,250 B). Move it to docs/ and keep the pinned phrases (§4).
8. **Important Rules restate the steps**: humanize 1217–1229, review-code 467–481, changes-description 272–284 (7,304 B). Keep only rules with no step home.
Rewrite A, review-code Step 3b (323–337): **1,720 → 513 B (measured)**. Before: 4 paragraphs on the `wfwatch` origin, the run-ID format and a long list of forbidden waits. After:
> In the turn that launches the workflow, print the real `runId` from the tool result, verbatim: [same 3-line block]. Then end your turn. Do not wait, poll, sleep, `Monitor`, `TaskOutput` or `ScheduleWakeup`; answer other prompts normally. The completion notification resumes this skill at Step 4.
Rewrite B, review-kludge Step 1 note (22–31): **1,018 → 295 B (measured)**. It keeps all three `check-review-kludge-git-shape.py` needles.
> **This step resolves no default branch.** Nothing here ever read the value, because every scope is a history window or a set of paths. Measured from inside a worktree, the old three-statement block was refused as *too complex to verify that it stays inside the worktree*. Do not reinstate it.
Rewrite C, docs-humanize 98–106: **1,355 → 515 B (measured)**. It drops the "three things about that one line" reasoning and keeps the actions: print, do not capture, omit the key on failure, no snapshot replay.
## 3. FIX findings (verified)
- docs-humanize:59 and :1224 say "23-agent". By the script, the count is 21 at 2 rounds, 16 at `--quick` and 27 at 3 rounds, +1 for repair: Inventory 2, Shape 5+1, Compose 1, judges 5 per round, an editor after every round except the last when `ROUNDS > 1` (line 1007), Audit 1. Line 30 is correct, so 59 and 1224 are stale. Outside the target set: workflow-resume/SKILL.md:8 says "4 to 26 agents", which is below docs-humanize's 27–28.
- changes-description:102 says the Step 2-INLINE counter "is refused on size alone". Lines 139/153/157 say the counter moved to `measure.py` to fix exactly that. Line 102 is stale.
- changes-description:80 lists only `--rounds N` / `--quick` as flags to strip. `--one-shot` and `--inline` (13–14) are flags too. Line 16 already gives the general rule, so line 80 is incomplete.
- changes-diagram: shell variables cross fences. `CR`/`STORE` are set at 27–28 and read at 126. `SKILL`/`OUT` are set at 71–72 and read at 91, 97 and 111. `$BASE` (74) is assigned only on the post-merge path (56) and never on the normal path. Verified here: a variable set in one Bash call is empty in the next. Fix: write literals, as review-code:78 prescribes.
- security-audit: `resources/scripts/init_audit.sh`, `record_tool_run.sh` and `redact_secret.sh` are referenced by no SKILL.md or stage file (grep). SKILL.md:90 hand-describes what `init_audit.sh` does, :104 describes tool logging and :78 describes redaction. Point to the scripts.
- security-audit:29: `--dry-run` says "Stages 1–5 only" and then "Stage 6 presents the plan". The flag contradicts itself.
## 4. Pinned wording per checker
- `check-workflow-scripts.py`: humanize and kludge are INLINE_ONLY, so exactly one `js` fence each. Extraction needs: move them to SKILLS; SKILL.md must name `$HOME/.claude/skills/<skill>/workflow.js`; humanize:106 and kludge:99 ("pass the script inline via `script`") would trip INLINE_REVIVED; no ALL_CAPS script identifier may sit near "Step N". Kludge 3c:391/397 "Step-3 … `LENSES`, `PROPOSAL_ITEM`" evades that regex through the hyphen but would point at nothing, so re-point it by hand.
- `check-review-mutation-rule.py`: artefact paths at :224/:242 point at SKILL.md. The driver accepts `.js` too (:272), so changing the path is enough.
- `check-kludge-synthesis.py`: reads the kludge fence from SKILL.md (:16–17). Re-point it to workflow.js.
- `workflow-resume/SKILL.md:90, :120` tell the agent to re-read the inline script for these two skills. Update both.
- `check-review-code-git-shape.py`: headings `## Step 0: Resolve What You Are Reviewing`, `## Step 1: Gather the Proposed Changes`, `### Step 1b:`, `## Step 4b:`. Step 0 prose must contain `too complex to verify` and `on size`, and keep `git fetch origin --prune` as its own fence. Step 1b prose must contain `shared checkout`, `~/.claude/review-worktrees` and `reset`, with `.claude/worktrees/review` at most once. Step 4b must not contain it. This blocks the 4b/5 ONDEMAND move unless the checker follows it.
- `check-review-kludge-git-shape.py`: headings for Step 1 and Step 2; no `DEFAULT_BRANCH` or git substitution in Step 1; `git log` in a Step 1 fence; prose must contain `too complex to verify that it stays inside the worktree`, `refused` and `read the value`.
- `check-swarm-payload-rule.py`: review-code Step 1 and changes-description 1a slices must carry `wc -c`, `check-transform.py`, `Take each section from its first `@@` to the end and hash that`, `carrying no `@@` at all`, `Only the work pair is guaranteed identical`, `never `files``, `on every diff rather than only a big one`, and a `>NN lines` trigger with a byte trigger in the same bullet. Own claims: review-code `scale table` and `reviewedFiles`; changes-description `eight` and `only complete inventory of what changed`. Both files must contain `content-addressed over each agent`.
- `check-scoped-variant-rule.py`: review-code `## Step 2:` must contain `**One swarm, whatever the harness lists.**`, `once per variant over one diff`, `Decline the variants, size one swarm here`, `neither makes the variants a scale decision` and `user-level `CLAUDE.md` carries the mechanism`.
- `check-swarm-opt-in-rule.py`: the review-code `- Re-run at a higher` bullet must contain `user's to authorise`, `offer it and stop there` and `rather than offering the re-run blindly`.
- `check-stdin-body-rule.py`: review-code and changes-diagram python heredocs are named as outside the rule (no wording pin). `check-commit-signing-rule.py` names security-audit only in a message. `check-diagram-template.py` and `check-py-root.py` pin changes-diagram's template and script, not SKILL.md. `profiles/check-transform.py` exempts changes-diagram/SKILL.md from one pair check (bilingual trigger list) and enforces all other copies.
## 5. Totals and risks
Six SKILL.md files total 232,657 B.
- **Conservative** (unpinned TIGHTEN/MOVE/ONDEMAND/DUPLICATE, pinned phrases kept, no checker edits): ~44 KB. By file: humanize ~4.9 K, review-code ~15.1 K, kludge ~9.6 K, changes-description ~10.0 K, diagram ~3.8 K, security-audit ~0.8 K. That is ~19% of the bytes loaded.
- **Aggressive** (adds script extraction, 79,839 B, and review-code 4b+5 ONDEMAND, 5,505 B, with the checker edits in §4): ~129.6 KB, ~56%. Each docs-humanize launch also stops emitting 63 KB of `script`, and each kludge launch stops emitting 16.6 KB.

Quality risks:
- An ONDEMAND file is only read if the trigger line names its condition exactly. The IaC/sibling-repo traps were real incidents, so their pointer must stay in Step 4.
- Moving history out removes the "why". The checkers keep the key phrases, but a reader may re-add a split block without the narrative. Link docs/ from each pointer.
- Script extraction changes the resume path and the fallback prompts. workflow-resume and kludge 3c must change in the same PR.
- The near-verbatim duplication between review-code and changes-description is enforced by `check-swarm-payload-rule.py`. Tighten both slices identically and never dedupe into one file.
- Estimates other than the 3 measured rewrites are ratio-based (0.29–0.38 kept).
