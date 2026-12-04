> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# AGENTS.md verbosity audit


## 0. How the files reach an agent (verified)

- AGENTS.md is not auto-loaded by any mechanism in this repo. No `@…md` import exists in `CLAUDE.md` or the profile `.claude/CLAUDE.md` files. No AGENTS.md or CLAUDE.md is a symlink to the other. No profile `settings.json` names `AGENTS`. The only route is the order at `CLAUDE.md:120`.
- `CLAUDE.md:120` orders a read of `README.md` and `AGENTS.md` in the target directory and every parent up to the root. The root has no AGENTS.md, so the root `README.md` (87,962 B) is paid in every area.
- The `skills/AGENTS.md` file does not fit one Read. The Read tool refused it: "File content (269.1KB) exceeds maximum allowed size (256KB)". The line limit is not the cause, because the file has 774 lines and the default is 2000. The home copy (274,280 B) is also over 262,144 B.
- `tests/check-claude-md-size.py` caps each CLAUDE.md at 100,000 chars. It tells the editor to move history "into the doc that owns the code". No size check exists for AGENTS.md, so that pressure moves the growth into AGENTS.md, which is a mandatory read under `CLAUDE.md:120`.
- Mandatory-read cost per work area: the sum of AGENTS.md and README.md from the target directory up to the root. These figures exclude the auto-loaded `CLAUDE.md` (78,207 B).

| Area of work | Bytes ordered read |
|---|---|
| `W/skills/<skill>/` | 375,857 (README 87,962 + profiles 12,375 + skills 275,520) |
| `W/hooks/` | 181,780 |
| `tools/forge-watch/` / `tools/claude-usage/` | 129,299 / 127,733 |
| `shell/` | 121,611 |
| `tools/agent-watch/` / `tools/worktree-sync/` | 120,131 / 108,298 |
| `profiles/larrabeedylan_home_pi/` | 114,334 |
| `profiles/` | 100,337 |
| `vscode/` / `lib/` / `git/` | 94,097 / 93,214 / 89,768 |
| `tests/` or root | 87,962 |

## 1. Size and split

The narrative share is a structural proxy: the bytes from the file's own rationale heading ("Why…", "The reasoning behind…", "The decisions behind…") to EOF, divided by the total. Two biases apply. For hooks, lines 20-36 (11,260 B) are narrative above the cut, so the 84% is a lower bound. For skills, the rationale sections embed bold rules, so 93% overstates how much can move with no rewrite. The estimated saving is the bytes moved out of the mandatory read, minus a one-line index per moved heading (the heading bytes). It is not a deletion.

| File | Bytes | Lines | Narrative (proxy, cut line) | Est. saving from mandatory read |
|---|---|---|---|---|
| `W/skills/AGENTS.md` (x2 work, home 274,280 hand-kept) | 275,520 | 774 | 258,820 = 93% (from :163) | ~253,100 (258,820 - 5,720 index). Leaves ~22 KB, which fits one Read |
| `W/hooks/AGENTS.md` (x3, plus the Pi symlink) | 81,443 | 239 | 69,024 = 84% from :38; 80,317 from :20 | ~77,300 (keep :1-19 and the `### Hooks` section :38-40) |
| `shell/AGENTS.md` | 33,649 | 170 | 27,379 = 81% (from :103) | ~27,000 |
| `tools/AGENTS.md` | 14,359 | 148 | 7,912 = 55% (from :115) | ~7,500 |
| `profiles/AGENTS.md` | 12,375 | 112 | 9,973 = 80% (from :47) | ~9,600 |
| `profiles/larrabeedylan_home_pi/AGENTS.md` | 13,997 | 205 | 2,630 = 18% (from :196) | ~2,500. The rest is a rule list, so keep it |
| `vscode/AGENTS.md` | 6,135 | 36 | 5,264 = 85% (from :16), but each paragraph opens with its rule | low; leave it |
| `lib/AGENTS.md` | 5,252 | 22 | 4,313 = 82% (from :18) | low; leave it |
| `git/AGENTS.md` | 1,806 | 15 | :15 restates :3-9 | ~300 |

## 2. Highest-value findings

1. **One file causes most of the cost.** `W/skills/AGENTS.md:1-162` holds the operational guidance (structure, inventory, worktrees, Workflow runs, forge data, skill env, autopilot invariants, adding a skill), about 16.7 KB. Lines 163-774 hold 69 incident sections (258,820 B). `:165-169` calls them reading "before changing `autopilot`, `pause`, `unpause`, `review-code` or either fix skill", but `CLAUDE.md:120` makes them mandatory for any change under `skills/`.
2. **The same incidents are told three times, in different words.** Each topic appears as a CLAUDE.md bullet, as a full-text bullet in `docs/conventions-rationale.md` (335,337 B; 137,207 B of bullets point at skills/AGENTS.md, 26,074 B at hooks, 26,558 B at shell), and as an AGENTS.md "Why" section. Measured overlap per sentence, against conventions-rationale:
   - At least 80% of 6-word shingles shared (near-verbatim): skills 4%, hooks 2%, shell 3%.
   - At least 50% of 4-word shingles shared (paraphrase): skills 25% (69,648 B), shell 27% (9,141 B), hooks 7% (6,019 B).
   So the duplication is the same story retold, not a copy-paste. A dedupe needs an editor, not a script.
3. **Files restate themselves.**
   - `tools/AGENTS.md:128` re-explains in 1,491 B the five traps of `:37-62`. `:132`, `:136`, `:140` and `:144` restate `:77-82`, `:86-90`, `:108-111` and `:92-96`.
   - `shell/AGENTS.md:109` says outright "the sections here repeat some of what is above in longer form".
   - `git/AGENTS.md:15` repeats `:3-9`.
4. **Three copies are maintained per incident.**
   - `check-transform.py` (`cmd_check`, :293-296) forces the work pair to be byte-identical (`WORK_PAIR_EXEMPT = {}`). It also forces home `hooks/AGENTS.md` to equal transform(work).
   - Home `skills/AGENTS.md` is in `TRANSFORM_EXEMPT` (:58). After transform, it differs from work by only 53 diff lines (reflect-* table and backlog, the forge adapter name, 4 paragraph tails).
   - Every new incident section therefore lands three times in each PR diff and swarm payload.
5. **The inventory table duplicates the session's skill listing.** `W/skills/AGENTS.md:9-30` (5,232 B) repeats the SKILL.md descriptions and is already stale (see §3).

Before/after (measured). This replaces `tools/AGENTS.md:128` (2,797 B) with 487 B, saving 2,310 B (83%) with no lost rule:

> `agent-watch`, `claude-usage` and `worktree-sync` once carried byte-identical build files, and two copies drifted: `agent-watch`'s `$(DEPS)` omitted `package-lock.json`, so a lockfile change never re-ran `npm install`, and it had no `.vscodeignore`, so its vsix shipped 97 files / 239KB against 6 / 24KB, including a dependency esbuild had already bundled. The installer reported success both times. The current shape and its traps are in "Five things" and "The packaging guards" above.

## 3. FIX findings (each one verified)

- `W/skills/AGENTS.md:18` (all copies) says "commits, commits, describes". The word is duplicated.
- `W/skills/AGENTS.md:20` says `fix-freeform` "Defaults to the repo's default branch, a one-shot description, no diagram and no review swarm". `W/scripts/skill-env.sh:36-40` sets `fix_branch new`, `fix_quick_description False`, `fix_diagram True` and `fix_review True`. Home `skill-env.sh:36` also sets `fix_branch new`.
- `W/skills/AGENTS.md:21` says `fix-linear` defaults to a diagram and a review swarm. Home `skill-env.sh:39-40` sets both to False, and the home copy (`:21`) carries the same claim.
- `W/skills/AGENTS.md:127-128` (home `:108`) says "`--review` is therefore on through `fix-linear` and off through `fix-freeform`". This contradicts `skill-env.sh`, which has one key per flag for both skills, and the file's own heading at `:462` ("One flag surface across both fix skills, differing by machine and not by skill").
- `W/skills/AGENTS.md:9-30`: the table omits `aidr`, `pause`, `unpause` and `security-audit`. All four have a `SKILL.md` in `W/skills/`.
- `W/skills/AGENTS.md:48` says the fix skills "leave cleanup manual (`git worktree remove`)". On the default path, autopilot is on and reclaims the worktree at Step 10d (`autopilot/SKILL.md:1032`, `:1038`).
- `W/skills/AGENTS.md:52` hand-lists the `workflow-runs.py` subcommands and omits `unlink` (`W/scripts/workflow-runs.py:459`). `CLAUDE.md:228` forbids hand-maintained subcommand lists.
- `W/hooks/AGENTS.md:36` (all 3 copies) says "Every body this repo's skills actually write says `PR`, `PR` or \"pull request\"". On the work (GitLab) profiles the skills write MR. This is the duplicated-token transform trap that `:30` of the same file describes. A transform-safe fix names neither token, for example "the short form or the full name".
- `tools/AGENTS.md:140` says "both tools set `"rootDir": "src"`". All three tsconfigs set it (`agent-watch`, `claude-usage`, `worktree-sync`).
- `shell/AGENTS.md:114` says "explained in `shell/AGENTS.md`" inside that same file. The text was pasted from the root.
- Home `skills/AGENTS.md:535` starts with a stray leading space (" Two fields look like freshness"). This is evidence of hand-maintenance drift.
- `CLAUDE.md:258` (outside the targets, but it points into them) has two errors:
  - It says "Never override a flag the user set (Rule 6)". In autopilot, Rule 6 is the one-branch scope (`autopilot/SKILL.md:1200`), and the flag rule is Rule 7 (`:1201`).
  - Its quota clause ("tightest window meter … derived by `group`") points to `hooks/AGENTS.md`, which has no quota content. That content is in `W/skills/AGENTS.md:536-555` and `autopilot/SKILL.md:344-363`.

## 4. What pins AGENTS.md content, per checker

- `profiles/check-transform.py`:
  - Pins the work pair to be byte-identical for both `skills/AGENTS.md` and `hooks/AGENTS.md`.
  - Pins home `hooks/AGENTS.md` to equal transform(work).
  - Exempts home `skills/AGENTS.md` from the content check only, by the `TRANSFORM_EXEMPT` key at :58. Presence is still enforced.
  - Rejects malformed `profile-only` markers.
  - Runs in CI (`check-transform.yml`) and as a warning in `install.sh`.
- `tests/check-transform-derive.py`:
  - Uses `skills/AGENTS.md` as its fixture name (:16).
  - Reads `module.TRANSFORM_EXEMPT[GUARDED_CONTENT]` (:157), so a KeyError follows if the entry is removed.
  - Asserts on the **real repo** that every allowlist entry still diverges (N == M, :276-285). Making the home copy transform-equal while the entry stays fails CI.
- No other checker reads AGENTS.md text. Directory walks (`listdir` and `os.walk` in `tests/`) target `SKILL.md` or the profiles only. These name AGENTS.md only in their RULES prose: `check-worktree-home-rule.py:195`, `check-wtclean-counts.py:129`, `check-slack-mention.py:64`, `check-swarm-payload-rule.py:179`, `check-feedback-superset-rule.py:152`, `check-worktree-rcs.py:309,390`, `check-review-code-git-shape.py:69`, `install.sh:155`.
- Unchecked pointers into AGENTS.md: 124 `→` pointers in `CLAUDE.md` (70 skills, 27 hooks, 9 shell, 7 tools, 5 vscode, 3 profiles, 1 pi, 1 lib, 1 git), plus the matching bullets in `docs/conventions-rationale.md`. No checker validates that a pointer's target holds the topic. `CLAUDE.md:258` above is a live miss.

## 5. Recommended structure, with the risk of each choice

1. **AGENTS.md = operational rules plus an index.** Keep the current-shape sections. Replace each rationale section with one index line: "Before changing X, read docs/rationale/<area>.md#<anchor>".
   - Gain: about 253 KB (skills), 77 KB (hooks), 27 KB (shell), 10 KB (profiles) and 7.5 KB (tools) leave the mandatory read. Skills then fits one Read.
   - Risk: an agent that changes a mechanism skips the "why" and re-opens a closed bug. Mitigate this with index lines phrased as conditions ("before changing Step 9 merge claims, read …"), not as titles.
2. **Put one copy of the rationale in `docs/`, outside `profiles/`.**
   - Gain: one copy instead of three, the transform no longer applies, and profile PR diffs shrink.
   - Risk: 124 CLAUDE.md pointers, the conventions-rationale pointers and 9 checker RULES strings go stale. No checker catches that, so add a pointer-target check, or repoint all of them in the same change.
   - Merge with `docs/conventions-rationale.md` (25% paraphrase overlap with skills) only by hand, per topic.
3. **Drop the skills inventory table** (`:9-30`) and keep the one sentence on work-only `reflect-*`.
   - Gain: about 5 KB, and it fixes 5 stale facts.
   - Risk: nothing lists a skill's file layout. The descriptions are already in each session's skill listing.
4. **Make home `skills/AGENTS.md` derivable.** Wrap the reflect-*, backlog and forge-specific paragraphs in `profile-only` sections, then drop the `TRANSFORM_EXEMPT` entry.
   - Gain: the hand-maintained copy goes away.
   - Risk: the same change must point `check-transform-derive.py` at another guarded entry, or it raises KeyError at :157 and fails N == M at :285. The paragraphs that name both forges (`:173`, `:662`, `:673`) need rewording to survive the transform.
5. **Narrow `CLAUDE.md:120`.**
   - Option: drop the root `README.md` (87,962 B) from the order. It is the human install guide, and CLAUDE.md already summarises the installer. This saves 87,962 B in every area.
   - Option: add "read the rationale index entry only for the mechanism you change".
   - Risk: README-only facts (the notification config table `README.md:826-840`, the flag defaults `:544-552`) stop being read. Move what agents need into the owning AGENTS.md first.
6. **Add an AGENTS.md size check** next to `check-claude-md-size.py`.
   - Gain: stops the size pressure moving from CLAUDE.md into AGENTS.md again.
   - Risk: a budget that fires on correct runs. Set it above the post-split sizes.
