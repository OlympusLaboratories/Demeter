> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# Audit: other skills (work_darwin canonical copies)

Byte counts are `wc -c` per loaded copy. One profile loads per machine, so savings are not multiplied by three.
"Est. saving" adds measured flagged ranges, minus a guessed replacement size. Only rows marked (m) have a measured after-text.

## 1. Summary table

| File | Bytes | Est. saving | Main problem |
|---|---|---|---|
| fix-feedback | 50145 | ~12.5 KB | Autonomous rules said 3 times (table :29-67, inline per step, Rules 1-3 :502-504). Incident history in rules (:10, :453, :511). 5 stale cross-references |
| reflect-week | 24357 | ~2.5 KB | Rules repeat steps (Rule 8 = :305, Rule 9 = :91, Rule 10 = :226). Rule numbering skips 1. Stale Q3 Notion IDs |
| plan-initiative | 21976 | ~0.5 KB | Mostly KEEP. `assigneeId` disagrees with plan-subtasks. "three specific humans" is hard-coded |
| plan-subtasks | 19242 | ~0.3 KB | KEEP. Step 2a runs `git config user.name`, and nothing uses the output (:60-66, 208 B) |
| pause | 16848 | ~2 KB | Important Rules :134-145 (1309 B) restate the steps. Wrong `git/ignore` claim |
| unpause | 14924 | ~1.7 KB | Rules :135-144 (1127 B) restate the steps. "Two things" has 3 bullets. Ambiguous "Step 9" |
| workflow-resume | 11006 | ~2 KB | Snapshot narrative :96-105 (2143 B). Rules restate steps. Description names a nonexistent "resume skill" |
| changes-explain | 9906 | ~1.2 KB | Persona quote and ELI5 bullets :11-22 (1867 B) repeat Rules 1-4 (:100-105) |
| aidr | 8221 | ~1 KB | Steps 4-5 (:92-121, 2062 B) copy the global CLAUDE.md writing section. TIGHTEN, do not delete (see risks) |
| changes-branch | 6904 | 1.25 KB (m) | Shows piped commands, then says they get blocked. The advice is given twice (:24-27, :39) |
| docs-update | 5101 | ~0.2 KB | KEEP. Repo-specific "installer behavior" (:83). No CLAUDE.md size check |
| reflect-self | 4599 | 0 | KEEP |
| commit-msg | 3144 | ~0.2 KB | Step 1d stat is unused. Ends with an offer to run `/commit`, which does not exist |
| reflect-peer | 933 | n/a | Incomplete: ends at Step 3 with no drafting or output step. Needs content added, not cut |
| **Total** | **197306** | **~25 KB (~13%)** | Body bytes, paid per invocation |

## 2. Highest-value findings

**A. fix-feedback: autonomous behaviour is stated three times (DUPLICATE).** The table :33-44 says "Each one is restated inline at its own step, and that inline copy is what governs".
The inline copies then repeat it: :113, :119 (dirty tree, also :50 and :117), :242, :307, :365-375, :459-471. Rules 1-3 (:502-504, 2228 B) repeat it a third time.
Keep the table and one inline line per gate. Cut Rules 1-3 to one sentence each. Delete :459-471 (740 B): it repeats the stdin block at :438-449.
:130, :184 and :282 state "never drop a source / one list" three times. Keep the :184 and :282 wording, because both are pinned (see 5).

**B. fix-feedback :10 (MOVE incident history), measured.** Before: 1087 B, the whole line. After: 222 B. Delta: -865 B.
- Before (tail): "That used to be false: Mode A's queue was a filter … It happened twice … An empty queue at least stops. A queue of one does not."
- After: "**The argument decides what is *fetched*, never what is *seen*.** Both modes build the queue from every unaddressed source they can reach. A thread list that is empty, or holds one item, never proves the queue is complete."
The first sentence is pinned and stays unchanged. The story already lives in [check-feedback-superset-rule.py](../../tests/check-feedback-superset-rule.py) RULES.
The same MOVE applies to Rule 10 :511 (history of the temp-file ban), :453, :22 (433 B, why there is no `--branch`), and :182 ("it was simply unreachable from here").

**C. changes-branch :14-39 (FIX + TIGHTEN), measured.** Before: 2004 B. After: 753 B. Delta: -1251 B.
- Before: the fenced `git symbolic-ref … 2>/dev/null | sed …` (:21) and `git branch -r | grep … | sed` (:32). Then :24-27 says that form "is frequently blocked". Then :39 says it again, together with the `$(git …)` warning.
- After: "Run each command bare: pipes, redirects and `$(…)` are refused by permission rules or the worktree guard." Then two bare fenced commands, a one-line fallback (`git branch -r`, take `main`/`master`), and "Run `git merge-base` alone and paste its SHA literally."

**D. workflow-resume :96-105 (MOVE).** 2143 B of "scar tissue" narrative explains why a snapshot `scriptPath` is wrong. Rule 2 (:120) already states the rule.
Keep one sentence: "Never pass the snapshot `scriptPath` that `list` prints; pass the live `workflow.js`, or the live inline script." Keep the cache-key paragraph (:100) as 1-2 sentences. Est. -1.3 KB.

**E. pause / unpause / workflow-resume "Important Rules" blocks repeat their steps line by line.** pause :134-145 is 1309 B. unpause :135-144 is 1127 B. workflow-resume :117-124 is 896 B.
Each rule is a one-line restatement of a bolded step sentence. Keep only the rules that add something, for example pause Rule 1 (write order). Est. -2 KB across the three.
Quality risk: low. The steps keep the bold statements.

**F. reflect-week run anecdotes (TIGHTEN).** These lines contain run-specific stories: :29-32 (PLAT-2409/2460), :113-114 ("7 of 20"), :291 (twelve MRs, zero reviewers), and :138 (hard-coded page IDs).
Keep the rules. Drop the dated examples. The :291 instruction (state the zero-reviewer finding) stays.

## 3. FIX findings (each one verified against the file)

- **fix-feedback :134 vs :146.** :134 says Steps 2c and 7b are "**not** uniformly skipped" in Mode B. :146 says "**Step 2c never applies**". :26 agrees with :146. Fix: drop "2c and" from :134. The home copy has the same contradiction (:145 vs :157, "Step 2b").
- **fix-feedback :316.** "the MR changes fetched in Step 2c". `mr-changes` is fetched in Step 2 (:89). This is work-only; the home copy :321 says `pr-changes`.
- **fix-feedback :433 vs :443.** :433 says the ID was "saved from Step 3". :443 says "the thread ID from the discussions fetched in Step 2". Neither covers IDs from 3b.5 (:276) or threads carried into Mode B. Fix: "the item's discussion ID (Step 2, 1B or 3b.5)". This is work-only; the home 7b text is different.
- **fix-feedback :494.** "After resolving one thread". Interactive runs never resolve (:475, Rule 3 :504). Fix: "After finishing one thread". The home copy has the same text at :502.
- **fix-feedback :508 (Rule 7).** "The user is expected to have the MR branch checked out locally". Step 2c checks it out. Fix: drop the sentence. The home copy has the same text at :516.
- **fix-feedback :385.** "in this repo, `node apps/portal/scripts/check-docs-links.mjs`". There is no `apps/` directory in Demeter, and the line applies to only one repo. Fix: delete the example. This is work-only.
- **pause :71.** "`git/ignore` covers only `**/.claude/settings.local.json`". [git/ignore](../../git/ignore) also lists `.vscode/settings.json` and `**/.claude/worktrees/`. Fix: drop "covers only …".
- **unpause :72.** "Re-run it under the mutex per Step 9's step 2". Unpause's own Step 9 is "Clean Up". The target is autopilot Step 9 item 2 (autopilot :979). Fix: "per autopilot Step 9, item 2".
- **unpause :123.** "Two things a resumed run must not do twice:" is followed by three bullets (:125-127). Fix: "Three things".
- **workflow-resume :3 (description, all 4 profiles).** "Also used by the resume skill". No `resume` skill exists; the caller is `unpause` (:88). Fix: "the unpause skill" (+1 B).
- **plan-initiative :298.** "`save_issue` with `assigneeId`". plan-subtasks :291 says "The assignee field is **`assignee`**, not `assigneeId`". The home copy :298 has the same text.
- **plan-initiative :313 (Rule 6).** "a distribution plan for three specific humans". The roster size varies. Fix: "for specific humans".
- **reflect-week :343-351.** The rules are numbered 0, 2, 3 … 10, with no 1.
- **reflect-week :138.** The Notion page IDs are hard-coded for Q3 2026. Today is 2026-12-03 (Q4). Fix: keep the ancestor-path check and drop the IDs.
- **changes-branch :21, :32.** The fenced commands use the pipe and redirect forms that :24-27 and :39 say get blocked (finding C).
- **changes-branch :67 vs :75.** :67 says to use `--stat` only "over 20,000 lines". :75 says any result over ~30 KB is hidden. 20,000 diff lines is far above 30 KB, so the two thresholds disagree. Fix: keep the :75-77 rule only.
- **commit-msg :108.** "You can run `/commit`". No `commit` skill exists in any profile, there is no `~/.claude/commands`, and this session's skill index has no `/commit`.
- **reflect-peer (whole file, 15 lines).** It stops after "Pull Peer's MRs" and has no drafting, voice or output step. reflect-self has those steps (Steps 3-5 and the output format).

These conflict with the global CLAUDE.md. They are for the user to decide, not FIX:
- changes-explain Step 5 (:88-96) ends on a menu of topics. changes-branch :91 ends on a question. commit-msg :108 ends on an offer. The global rule says "Never end with a … menu".
- changes-branch :10 says "Stash … uncommitted work first". The environment rules forbid a bare `git stash`, because the stash stack is shared.
- changes-explain :109 hands critique to "the fix-feedback skill". Critique is more likely review-code's job.

## 4. Frontmatter (all 24 SKILL.md files in work_darwin)

- 10 skills have frontmatter. Their descriptions total **5269 B**, paid in every session. Largest: autopilot 994, ping 506, docs-humanize 565, security-audit 547, fix-freeform 514, workflow-resume 480, aidr 458, pause 414, changes-diagram 405, unpause 386.
- 14 skills have **no frontmatter**: changes-branch, changes-description, changes-explain, commit-msg, docs-update, fix-feedback, fix-linear, plan-initiative, plan-subtasks, reflect-peer, reflect-self, reflect-week, review-code, review-kludge.
  This session's skill index (home profile) shows only their H1 title, for example "changes-branch: Branch Context Loader", "fix-feedback: Feedback — Review Feedback Handler", "commit-msg: Commit Message Generator", "docs-update: Document — Update Project Documentation".
  None of them carries trigger phrases. fix-feedback's index line does not say it posts to the forge or that it takes `--autonomous`.
  The reflect-* skills ship only in the work profiles. Their index text ("Weekly Engineering Snippet Generator" etc.) is inferred from line 1, not observed.
- Add short trigger-only descriptions only where under-triggering is plausible. Measured drafts: fix-feedback 259 B, changes-branch 164 B, commit-msg 136 B.
  Frontmatter cannot carry profile-only markers (profiles/AGENTS.md), so each one is either transform-safe or goes on the allowlist.
- Trim autopilot: the 994 B describes mechanics. A measured 376 B draft keeps every trigger phrase except "put it on autopilot", "handle it autonomously" and "ship this without checking in" (-618 B).
  Trim docs-humanize: its last sentence ("Five adversarial personas …", 147 B) is mechanism, not trigger.
- Overlapping triggers:
  - aidr ("wall of text", "a ticket", "too long") overlaps docs-humanize ("wall of text", "a Linear ticket", "needs tightening"). Split them: aidr for chat output, docs-humanize for a document to keep.
  - unpause ("resume the run", "pick the run back up") overlaps workflow-resume ("resume the workflow", "pick up where it left off").
  - unpause "carry on with that ticket" can collide with fix-linear.
- Net effect per session: -618 -148 +1 = -765 B from trims. The three measured additions cost +559 B, so the net is about -206 B with those three added.

## 5. Pinned wording, totals, risks

These tests pin wording in the target files. All of them run against every discovered profile, home included.
- [check-feedback-superset-rule.py](../../tests/check-feedback-superset-rule.py) slices fix-feedback by section: the modes opener (`This skill runs in one of two **modes**`), `## Step 3: `, `### 3b.2 `, `## Step 4: `, and `**What it does NOT relax`. A pinned sentence moved to another section fails.
  - Required: "decides what is *fetched*, never what is *seen*"; "sweep the conversation … as Mode B does"; "exactly as Step 1B does"; "merge what it finds into the same queue"; "Mode B plus a fetch"; "Never present one source while silently dropping the other"; "one numbered list whatever the sources"; "no thread ID** until Step 3b posts it"; "In Mode A this run already has them"; "double-post would come from"; "Stop only when every source came up empty"; "name the sources you checked"; "empty thread list is never on its own a reason to stop"; "in both modes.**"; "**Every source empty**".
  - Two regexes include `**`. Removing the bold breaks them.
- [check-stdin-body-rule.py](../../tests/check-stdin-body-rule.py), for fix-feedback: the `create-diff-comment` path and the `reply-to-thread` path must each keep a quoted heredoc AND a scratchpad-file form. The file must keep "reads the text of the whole command" (Rule 10). It must never contain "temp files with redirects", "the only sanctioned form", or a `"<reply_text>"` argument. So :459-471 can go only if :438-449 keep both forms.
- [check-quota-gate-rule.py](../../tests/check-quota-gate-rule.py) slices pause `## Step 4: Arm the Return` and unpause `## Step 4: Check There Is Budget`, each to `## Step 5`.
  - pause requires "only for a session-group window", "any other window is the user's call: ping and stop", and "key this on the meter's group rather than on an id".
  - unpause requires "whose group is session or weekly" and "read it by group rather than by the id session".
  - The "six filings" history sentences are not pinned. They can MOVE.
- [check-run-checklist.py](../../tests/check-run-checklist.py) scans every SKILL.md and forbids `items` on an items file. Keep unpause :80 (`run-checklist.py items` on a fetched page).
- The staging and commit-signing tests only quote commit-msg in their RULES text. No regex opens commit-msg/SKILL.md. Neither test reads workflow-resume.
- Unenforced coupling: workflow-resume :90 and :120 hard-code `review-kludge` and `docs-humanize` as inline-only. [check-workflow-scripts.py](../../tests/check-workflow-scripts.py) checks INLINE_ONLY but not this prose.
- [profiles/check-transform.py](../../profiles/check-transform.py): every edit must land in work_darwin, work_linux and home. fix-feedback's home copy is TRANSFORM_EXEMPT, so edit it by hand. Its step numbering differs (2b, not 2c).

**Totals.** Body: about 25 KB of 197306 B (about 13%), paid per invocation. 2.1 KB of that is measured (B, C); the rest is estimated. Descriptions: about -0.2 to -0.8 KB per session, depending on how many descriptions are added.

**Quality risks.**
- aidr: the global CLAUDE.md says aidr is the backstop when the always-loaded section fails. Keep the Step 4-5 checklist and drop only the examples. Do not replace it with a pointer.
- fix-feedback: the inline autonomous copies "govern" (:33). Cut the table or Rules 1-3, never the inline lines, or a step reader loses its gate.
- MOVE of history: the "why" sentences stop a later editor deleting a rule as redundant (see stdin-rule RULES). Move them to the test RULES text or docs/, do not delete them.
- New descriptions raise the per-session cost. Add them only where a skill is under-triggered.
