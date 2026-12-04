> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# CLAUDE.md audit: a938a05 "bring claude.md into limits"

Line refs: "old N" = `a938a05~1:CLAUDE.md` line N. "now N" = current [CLAUDE.md](../../CLAUDE.md) line N (HEAD ce68a03).
"rat N" = [docs/conventions-rationale.md](../../docs/conventions-rationale.md) line N. "bN" = Conventions bullet index (0-based).

## 1. Rule-loss findings
Nothing was deleted outright: all 162 old Conventions bullets are in the rationale doc verbatim. The loss is from auto-load.

### Bad pointers (verified): the `→` target does not hold the dropped rule. The rule now lives only in the rationale doc.
- b49 old 559 → now 237. The pointer `tests/run-all.sh rules` has no shellcheck, shebang or zero-guard text.
  The detail is only at rat 62 and in the `shell-checks.yml` step itself.
- b119 old 629 → now 308. Gotcha lost: `git checkout -- <path>` also reverts the unstaged change, so the pristine
  copy goes in the scratchpad. It is absent from `tools/forge-watch/README.md` (the pointer) and is only at rat 132.
  The `RECONCILE_AUTHOR` rule is kept at now 308, but the README does not have it either. Only `run-checklist.py` does.
- b120 old 630 → now 309. Gotcha lost: `sed "/^QUERY='/,/'$/p"` opens and closes on one line, so the pin passes vacuously.
  It is only at rat 133, not in the README.
- b121 old 631 → now 310. "never a retry" is kept, but the pointer `tests/check-serialized-merge-rule.py` contains no
  "retry" or `allow_auto_merge` text.

### Unclear or changed meaning (verified)
- b57 old 567 → now 246 "Never exempt whole files". This is now absolute. The same checker declares whole-file
  `OWNERS`/`SHELL_OWNERS` (tests/check-discovery-owner.py:23,30). Its RULES says the whole-file exemption is "WORSE HERE"
  (:123), which is a scoped judgment, not a ban.
- b56 old 566 → now 245. The rule is keyed on "every checker carrying a `slice_at` copy" and the heading says "five copies".
  There are now 6 `def slice_at` (check-quota-gate-rule.py was added after a938a05). The same logic also lives under
  `find_one`/`slice_from` in 5 more files (review-code-git-shape, review-kludge-git-shape, swarm-payload-rule,
  serialized-merge-rule, verdict-provenance-rule). A grep for `slice_at` misses them. The bullet has no pointer.
  (check-quota-gate-rule.py's copy does mask the start anchor, so it complies.)
- b27 old 537 → now 215 "Never invent a route around the credential". The sanctioned exemptions are dropped
  (the borrowed dependency tree and the provider-free Terraform harness). The pointer has them
  (profiles/<p>/.claude/skills/AGENTS.md:344), but a reader of root alone may ban them.
- Profile, old work.md:169 "Offer depth … close with the few things you could expand on" → now profile line 50
  "Leave depth out". This is a deliberate reversal and matches the aidr "Expand" removal in all 3 profiles.
  It is a changed meaning, not a loss. No other skill still offers an Expand menu (grep).

### Lost from auto-load, kept at the pointer (by design; risk only if the agent never follows `→`)
These come from the first pass, which searched each pointer file. I re-verified 4 of them (marked *).
- Chunk b0–40, 21 items in b14,15,17*,19,20,21,22,23,24,25,28,29,31,33,34,36,37,38. Examples:
  - b17 (old 527 → now 205): ban on `${FOLDER:+--folder "$FOLDER"}` (bash vs zsh argument count)*.
  - b21 (old 531 → now 209): pass `--iac` whatever `--merge` resolved to.
  - b22 (old 532 → now 210): never quote the forge's rejection text.
  - b34 (old 544 → now 222): keep `2>/dev/null` on `git symbolic-ref`.
- Chunk b122–161, 31 items in b122*,123,124,126,132,134,135*,136,145,149,150*,151,152,156. Examples:
  - b122 (old 632 → now 311): the work profile defaults `fix_merge` to `false`*.
  - b135 (old 645 → now 324): use `Part of` for contributing tickets*.
  - b150 (old 660 → now 340): do not replace the pull with `git merge --ff-only` outright*.
  - b156 (old 666 → now 346): Step 3b.2's dedup check is load-bearing.
- Chunks b41–81 and b82–121: every dropped rule except those listed above was found in its pointer file.
- First pass only, not verified by me: b33 (now 221) is ambiguous on whether "git" in the helper filename matters.
  b119 (now 308) dropped the "ahead of a green pipeline" condition. b120 (now 309) does not say whose stamp is future-dated.

### Other sections
- The Project Overview, Context Discovery, Install Script and When Making Changes sections changed only by
  additions (size-budget notes).
- Repo Structure went from 39,472 B (old 7–440) to 9,077 B now. These non-test annotations are gone from root
  (0 grep hits) and live at rat 176+:
  - `workflow.js` "never re-sent or snapshotted"
  - forge-watch "no external jq"
  - publish-artifact "public when a --purpose is named"
  - Pi "see its AGENTS.md"
  The `snapshot` trap itself survives at now 335.

## 2. Method and coverage

- I extracted the old Conventions bullets (old 503+) and the a938a05 bullets (178+). They paired 162:162 by bold
  heading with 0 mismatches. 75 bullets were unchanged and 87 were compressed.
- A first pass compared all 87 compressed bullets OLD vs NEW for prescriptive content, then grepped root
  and the pointer files. I re-verified every BADPOINTER/UNCLEAR line above and 4 of the "kept at pointer" items.
  The rest of the ~52 "kept at pointer" items rest on the first pass's searches.
- Pointer existence is mechanical: 440 of 440 `→` targets exist (`<p>` expanded to every profile).
  Pointer content was checked only for bullets with dropped prescriptive text.
- 7 compressed bullets have no pointer: b9, 10, 53, 54, 56, 58, 60. Their dropped text is only in the rationale.
  The first pass judged it history, except b56 (above).
- Not checked one by one: the ~330 dropped lines (mostly per-checker comments) from the old tests roster. Each checker's
  `rules` output owns that text. The first pass's "prescriptive vs narrative" split is a judgment call.
- Profile CLAUDE.md and aidr SKILL.md: full diff read for work_darwin. home_darwin and work_linux show the same
  line counts in the commit stat (114 each) but were not read. The rationale doc's other ~158 bullets were not re-audited.

## 3. Current state: savings and FIX findings (measured)

### Growth since a938a05
- Root CLAUDE.md: 76,303 → 78,207 B (+1,904) across #120, #124 and #125. The profile CLAUDE.md files have 0 growth
  (work 11,933 B; home 11,932 B). The rationale doc: 330,333 → 335,337 B (+5,004).
- FIX now 331 (559 B, added by #120): the heading is an incident title, and "The id set is not stable — … back four
  days later — which is why nothing keys on a name." (136 B) is history. This breaks root lines 7–10 ("Add only the rule here").

### Root CLAUDE.md
- FIX duplication: the quota-gate rule is stated 3 times, at now 258 (572 B), 330 (411 B) and 331 (559 B).
  Merging 330 and 331 into one rule bullet saves roughly one bullet (~400–550 B). Not pinned by any test I found.
- Lines 242–244 (311 + 444 + 474 B) restate profile sections that Demeter sessions also load.
  Line 244 is named in check-scoped-variant-rule.py, so treat it as pinned until that checker is read.
- Conventions headings: 164 bullets, 10,261 B of bold headings. 35 headings are over 90 chars (4,023 B), mostly
  incident narratives ("The X was Y, and Z…"). Rewriting them as short rule names is the largest free saving.
  This is an estimate; I found no test that pins the heading text.
- The tests roster (48 lines, 5,255 B) is pinned in both directions by check-claude-md-roster.py. It is not free to cut.
- FIX b49/b119/b120/b121: add the 4 gotchas to their pointer files, or point those bullets at the rationale doc.
- FIX b57: scope "Never exempt whole files" to the scratch-tree fixtures.
- FIX b56: name `find_one`/`slice_from`, or point to a roster.

### Profile .claude/CLAUDE.md (loads in every session, every repo; 11,933 B)
- Section sizes:
  - Write-for-human: 3,630 B
  - No comments: 1,957 B
  - Spawn subagents: 2,290 B
  - Scoped variants: 2,743 B
  - Skill edits: 810 B
  - Keep small: 390 B
- FIX self-contradiction: "Keep every CLAUDE.md small … put the history … elsewhere" (lines 183–188) sits beside
  history at lines 149–156 (663 B, "Claude Code 2.1.241 … moved inside twelve hours") and reasoning at lines
  102–110 (604 B, agent-watch). Lines 149–156 are pinned by check-scoped-variant-rule.py ("cost reason is pinned too").
  Cutting them needs a checker change.
- The scoped-variant section (lines 131–168, 2,743 B) is Demeter-only but loads in every repo. Its checker requires
  the user-level file to "carry the mechanism", so moving it needs a checker change. Lines 158–164 say "Rule 18 cannot
  see it", while autopilot Rule 18 now mentions scoped variants. The checker pins that wording on purpose, so this is
  not a contradiction.
- Write-for-human duplicates the `/aidr` skill's rules almost point for point. This is intentional, so I report it
  as overlap, not a FIX.
- Home vs work: the only difference is line 72 ("merge request" vs "pull request"). work_linux = work_darwin.
