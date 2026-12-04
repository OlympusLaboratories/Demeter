> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# autopilot/SKILL.md verbosity audit (work_darwin canonical, 1213 lines, 216,433 B)

Bytes are measured per line range with a script. "Save C/A" = conservative/aggressive estimate from the model in section 5.
Home copy: after mapping MR→PR vocabulary, the text differs only at L645 (`gitlab-api.sh` vs `github-api.sh`). The config differs, and that matters: `merge_claim_label` is `""` on work_darwin/work_linux and `"merging"` on home (skill-env.sh:32), and `forge` is gitlab on work (skill-env.sh:10).

## 1. Sections

| Section | Lines | Bytes | Class | Save C / A |
|---|---|---|---|---|
| Frontmatter | 1-4 | 1,032 | KEEP (trigger text) | 0 / 0 |
| Preamble, args table | 5-28 | 3,852 | TIGHTEN (L12 metaphor, L14 repeats 73-94); FIX L10 vs L27 | 434 / 434 |
| Owns/inherits, Three ways in | 29-44 | 2,547 | DUPLICATE of L25-27 + Rule 7 | 0 / 0 |
| Amending a run in flight | 45-72 | 4,971 | FIX L49/51; ONDEMAND table 57-72 (amendment route only) | 0 / 3,623 |
| Asking mid-run | 73-94 | 3,990 | TIGHTEN; L83 incident DUPLICATE of L369 | 727 / 727 |
| Re-auth gate | 95-121 | 5,182 | KEEP trigger + 4 steps inline (safety); MOVE 118-120; Rule 19 DUPLICATE | 484 / 3,102 |
| Run checklist | 122-182 | 7,576 | MOVE L124, L139 incident; amendment seed 165-181 pinned | 708 / 961 |
| Decision record + entry + format | 183-256 | 11,108 | MOVE L185, L195 (history); KEEP 207-247 | 1,461 / 1,461 |
| `--merge false` | 257-264 | 1,450 | DUPLICATE of L60, 758-766, 894-896; FIX L263 vs L27 | 0 / 0 |
| Step 0, 0b | 265-320 | 7,023 | KEEP | 0 / 0 |
| 0c Reading the quota | 321-355 | 6,882 | MOVE L346/350 narrative (pinned); ONDEMAND L342 API fallback | 0 / 1,554 |
| 0c When to pause, journal, gate | 356-397 | 6,627 | TIGHTEN L367/369 (pinned phrases); FIX L379 | 334 / 1,642 |
| Step 0d + Every route armed | 398-431 | 5,197 | DUPLICATE (424-431 repeats 414 and L71; Rule 12) | 748 / 748 |
| Step 1 | 432-448 | 3,228 | MOVE L438; L443 DUPLICATE of Rule 9 + global CLAUDE.md | 676 / 676 |
| Step 2 Commit | 449-474 | 5,418 | KEEP rules; MOVE L459/467/473 measurements (all pinned) | 0 / 2,802 |
| Step 3 Describe | 475-492 | 3,266 | MOVE L483 incident | 658 / 658 |
| Step 4 + flag checkpoint | 493-515 | 5,563 | MOVE L499 tail, L508, L510; TIGHTEN L512 | 2,253 / 3,073 |
| 4a | 516-523 | 1,480 | KEEP | 0 / 0 |
| 4b open the MR | 524-620 | 13,766 | ONDEMAND multi-ticket 530-576 (pinned); MOVE L597; FIX L576 | 770 / 6,196 |
| Step 5 watcher | 621-670 | 12,485 | TIGHTEN L631/635; MOVE 643-653 (pinned); L657-669 DUP Rule 2; FIX L635 | 1,108 / 4,458 |
| Step 5b swarm | 671-694 | 4,076 | MOVE L687 incident; FIX L677 | 382 / 382 |
| Step 6 review loop | 695-722 | 8,059 | MOVE L703 (pinned), L715; FIX L721 | 1,021 / 1,810 |
| Step 7, Step 8 header | 723-744 | 1,875 | KEEP | 0 / 0 |
| 8 green plan + running apply | 745-792 | 7,105 | MOVE L760; L758/764 DUP of 257-263; FIX L749, L756 | 518 / 518 |
| 8b diagram | 793-812 | 4,438 | MOVE L797; TIGHTEN L805-807 | 1,499 / 1,930 |
| 9 base check | 813-899 | 11,355 | KEEP recipe; MOVE L835-837, 880-886 narrative (all pinned) | 0 / 3,203 |
| 9 verdict re-read + blocking verdict | 900-940 | 7,993 | MOVE L918; FIX L914 | 518 / 518 |
| 9 Serialize the merge | 941-1015 | 17,551 | ONDEMAND 948-1000 (13,845 B, dead on work); keep 945-948 + 1002-1015 inline | 284 / 15,965 |
| 9a delete branch | 1016-1039 | 3,106 | TIGHTEN L1024 | 231 / 406 |
| 10 stacks | 1040-1064 | 3,305 | ONDEMAND (stack runs only) | 0 / 3,155 |
| 10b verify, remediate, stack | 1065-1101 | 4,904 | KEEP | 0 / 0 |
| 10c run deploy | 1102-1122 | 2,219 | MOVE L1117 history | 557 / 557 |
| 10d reclaim checkout | 1123-1151 | 8,922 | TIGHTEN 1135-1148; ONDEMAND 1145-1148 failure modes | 2,175 / 4,912 |
| 11 close + when to stop | 1152-1192 | 8,308 | KEEP; L1162 narrative pinned; 1163-1168 DUP of 8b | 0 / 408 |
| Important Rules 1-19 | 1193-1213 | 10,574 | DUPLICATE: every rule restates a step. 2/7/8/12/16/17/19 unpinned; 13 and 18 pinned | 4,614 / 6,679 |

## 2. Eight highest-value findings

1. **The merge queue is dead text on work profiles.** L948-1000 = 13,845 B and only runs when `merge_claim_label` is set. It is `""` on work_darwin/work_linux (skill-env.sh:32). Move it to `autopilot/merge-queue.md`, read when the label is non-empty. Keep inline: the Empty/Set bullets (947-948), "merge directly where the mutex was taken" (L1005), and "release on the way out of a failure" (L987). These are safety-critical. Blocker: check-serialized-merge-rule.py slices 941-1015 and pins about 30 phrases there.
2. **Incident and measurement history is about 10 KB of unpinned prose.** Lines: 12, 120, 124, 185, 195, 438, 483, 508, 510, 597, 687, 715, 760, 797, 918, 1117 (9,964 B). Move it to `docs/conventions-rationale.md`. Example A, L195 (1,039 B → 0): "This used to be a single write at Step 11.3, and there it could not do its job…". L193 already states the rule, so delete L195.
3. **Important Rules restate the steps (10,574 B).** Example E, Rule 2 L1196: 721 B → 184 B:
   `2. **Never yield with nothing armed.** Step 5 owns the rule: confirm something will wake the next turn, do the next item instead of announcing it, and name what blocks an empty queue.`
   Rules 7, 8, 12, 16, 17 and 19 also repeat their step at length (L1201 1,372 B; L1213 933 B).
4. **Step 10d has the most prose per action (8,922 B).** Example B, L1147: 2,636 B → 552 B:
   `- **A pull refused for unstaged changes in the main checkout is noise.** Do not commit or stash the dirty file: it is the user's. Read the sweep and catch-up lines, not the exit status: "1 worktree(s) removed, 1 branch(es) deleted" beside "Fast-forward" is success. A 0 branch count beside a removed worktree means the branch was kept; say so in one line. If the catch-up refuses (local commits on the default branch, or an incoming commit would overwrite the dirty file), name which and leave it. Never run git fetch --prune or wtclean by hand.`
5. **The flag checkpoint carries Stop-hook internals.** Example C, L512: 1,925 B → 399 B:
   `An owed artefact must be an **open item on the run checklist**. The Stop gate holds a turn end only when nothing is in flight and items remain open, or when an item waits on "workflow <wf id>" whose run has ended. It cannot see a Monitor wait or an item never put in flight, and reconcile never ticks review. A skipped tick against a flag the user set true needs the user's word (Rule 7).`
6. **Arming is stated at least five times.** See L49, L71, 398-431 (5,197 B), Rule 12 (L1206) and the fix skills' Step 0. The "stated twice and a run skipped it" line repeats at L124, L203, L422 and L892. Keep Step 0d plus the checklist item. Make the rest pointers.
7. **The budget-question ban is stated five times.** See L83, L369, L388-396, Rule 7 (L1201) and Rule 13 (L1207). The "weekly 85%" incident is told at L83 and L369. L369 and Rule 13 hold the pinned phrases, so keep those two and point to them.
8. **Step 4b multi-ticket probe (530-576, 5,576 B) is ONDEMAND.** It only matters when a change covers more than one ticket. The measurement table and the paragraphs at L542, L564 and L566 belong in docs. check-run-checklist.py pins about 15 phrases in it, including the 29 Nov date at L532, so the move needs a checker edit.

## 3. FIX findings (verified)

- **L49 vs L51:** "Three rules govern every amendment, and a fourth…" is followed by "Three rules govern every amendment:". There are four rules and two lead-ins. Rewrite D (288 B → 167 B) makes arming bullet 4 and keeps it.
- **L379:** "Three fields are enough to keep current:" introduces four bullets (L381-384).
- **L677:** "the same reason Step 1 forces a merge request in the first place". Step 1 (432-447) forces nothing, and L35 says forcing `new` is wrong.
- **L721:** "escalate per Step 10". **L756:** "is a Step 10 escalation". Step 10 covers stacked MRs. Escalation is Step 11 "When to stop" (L1174-1191, and L1179 names the destroying apply).
- **L749:** "since a push revokes the approval" contradicts L718, which says revoking is the repository's own setting and never a given. check-verdict-provenance-rule.py `REVOKES` refuses this claim only inside 717-721, so L749 escapes the check.
- **L576:** "The magic-word form is documentation rather than a measurement taken here" contradicts L532-542, which record the 29 Nov 2026 measurement of closing and contributing words. Only the merge-time transition is inferred (L566).
- **L635/640 (work copy):** the skill says to prefer `tools/forge-watch/watch.sh`, but watch.sh polls only through `gh api graphql` (watch.sh:180) and has no GitLab path. The work forge is gitlab. check-watcher-cwd-rule.py pins the watch.sh call in every profile.
- **L914 (work copy):** names `pr-review-list`/`pr-reviews`. These and the L928-931 ladder subcommands have 0 matches in gitlab-api.sh and 12 in github-api.sh. L926 tells the agent to ask `help` first, so the ladder is guarded. L914 is not.
- **L10, L263 vs L27:** L27 says "No default is written in this file". L10 and L263 state defaults anyway (`fix_autopilot` true, `fix_merge` false on work). The values match skill-env.sh:35/41 today, so this is a contradiction that goes stale on the next config change, not a wrong value yet.

## 4. Pinned wording (checker → SKILL.md lines)

- **profiles/check-transform.py**: all four copies must stay transform-equal. Make each edit once and derive it to the others.
- **check-commit-signing-rule.py**: slice "## Step 2: Commit" (449-474). Pins L469 (`commit.gpgsign=false`, `--no-gpg-sign`, "repository's own configuration"), L471 (re-auth gate) and L473 (cannot run gpg, red herring, `gpg.format=ssh`, `%G?`/`%GS`).
- **check-staging-rule.py**: Step 2 slice pins L453 (banned forms, "immediately before the commit"), L456, L459 ("sitting in the tree", "silently drop", "run's own paths"), L461, L464 and L467. Base-check slice pins L874 ("nothing under the repositor", `mktemp -d`), L877 and L880 ("prompt is the weaker half", "both wrote into the repositor", "attributable").
- **check-quota-gate-rule.py**: Step 0c slice (321-397) pins L344, L346 ("key on group, never on a list of ids", "legacy five_hour field null"), L348, L350, table rows L362-364, L369, L373 and L375. It refuses the id-keyed sentences. Rule 13 slice pins L1207.
- **check-feedback-superset-rule.py**: L701 (no-URL invocation) and L703 (three phrases).
- **check-swarm-opt-in-rule.py**: Step 5b pins L681 and L683 ("4M subagent tokens", "quarter of a session window", `*offering*`, "authorised **one** swarm"), plus L14 "trust your judgment". It refuses the old grant sentence.
- **check-scoped-variant-rule.py**: Rule 18 (L1212), seven phrases including the anti-skip clause.
- **check-watcher-cwd-rule.py**: Step 5 slice pins L635, L637, L640 (`cd … &&`, `--repo`, `--checklist`), L643, L647, L649, L651 and L653.
- **check-serialized-merge-rule.py**:
  - Base-check slice (815-899): L833-894, about 15 phrases. No `$(git` is allowed in fences, and "substitution is what offends" is refused.
  - Claim slice (941-1015): about 30 phrases, including "1.3, 2.7 and 6.4 seconds", "40 minutes behind five successive holders" and "three hours".
  - It also checks the `forge`/`merge_claim_label` pairing in skill-env.sh.
- **check-verdict-provenance-rule.py**: 717-721 ("re-triggers the review", "stale-review rule", refuses "a push revokes approval") and 900-915 (L908, L910).
- **check-run-checklist.py**: amendment slice 165-183 (template call L170), multi-ticket 530-576 (about 15 needles), L595 link paragraph, and Step 11 item 1 (L1156-1162).
- **Prose mentions only, no pins**: check-wtclean-counts.py, check-worktree-rcs.py, check-worktree-home-rule.py, check-forge-watch.sh, check-verdict-commands.sh.

## 5. Realistic total saving

How the estimate is built (computed by script from measured line bytes):
- MOVE set: deleted whole.
- DUPLICATE set: replaced by a pointer of about 150 B.
- TIGHTEN set: the share that stays is the share measured in the rewrites. Conservative uses 0.58 (rewrite D, the least compressed). Aggressive uses 0.26 (rewrite E).
- Overlapping ranges are counted once. One known double count of 484 B (L120) is left in the aggressive figure.

- **Conservative: about 22,159 B (10.2%).** This covers unpinned paragraphs only and needs no checker edits. It also fixes the nine FIX items.
  Risk: low. Removing the "why" can let a later editor re-litigate a rule, so the moved text must land in docs/conventions-rationale.md with a pointer.
- **Aggressive: about 72,560 B (33.5%).** This adds tightening of the pinned narratives (23,670 B before, kept at 0.26) and six ONDEMAND files: merge queue, amendment table, multi-ticket, 10d failure modes, stacks, and re-auth detail.
  Risks:
  - Edits are needed in about 7 checkers.
  - Each ONDEMAND file only works if the agent reads it when the trigger fires. A skipped read of merge-queue.md on home means an unserialized merge.
  - Several pinned narratives were pinned because a reworded rule regressed before (quota gate, staging, scoped variants).
  - Keep the re-auth trigger list and its four steps inline. Keep the base-check recipe, `require_human_approval` (L1002) and the `--merge false` holds inline.
