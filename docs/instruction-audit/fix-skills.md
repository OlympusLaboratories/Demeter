> Detail appendix to [the instruction-file audit](../instruction-audit.md), at commit
> `ce68a03`. Findings here were read once unless the summary marks them "Checked".
> Where this page and the summary differ, the summary is right.

# Verbosity audit: fix-freeform, fix-linear, ping (work_darwin canonical copies)

Bytes come from a section splitter run on each SKILL.md (headings `#`–`###`, fences masked). "Saved" for TIGHTEN rows applies the cut ratio of the four rewrites measured in §2: 65–75%, or about 50% where the section holds rules that must stay. MOVE rows count section bytes minus a one-line pointer. ONDEMAND = move to a sidecar file in the skill directory and read it when the path fires. **G** = checker-gated: the edit needs a checker change (§4).

## 1. Per-file tables

### fix-freeform (92,599 B; home copy 94,881 B, +2.3 KB home close-out section)
| Section | Lines | Bytes | Class | Est. saved |
|---|---|---|---|---|
| Frontmatter, title, flag table, parse note | 1-28 | 3,748 | TIGHTEN (l.25 sameness para, l.27) | 700 |
| Step 0 resolve | 29-42 | 1,024 | KEEP | 0 |
| Publish run checklist | 43-80 | 5,526 | TIGHTEN; second-branch para l.79 (1,157) ONDEMAND; `--claim` reason l.58 to 1 line | 2,500 |
| Autopilot on / `/autopilot` amend | 81-94 | 2,287 | TIGHTEN | 700 |
| Arm the phone | 95-112 | 3,702 | TIGHTEN + FIX (F5, F6) — measured | 2,403 |
| 1a, 1c | 115-122, 157-169 | 948 | KEEP | 0 |
| 1b interrogate (freshness rules, claim checks) | 123-156 | 5,653 | TIGHTEN (keep thresholds) | 1,800 |
| Step 2 intro, 2a, 2c, 2e | 170-191, 236-253, 338-349 | 2,776 | TIGHTEN l.174 (sameness with fix-linear) | 400 |
| 2b escalation checks | 192-235 | 4,879 | TIGHTEN (`--iac` re-seed reasons l.212-216) | 1,500 |
| 2d worktree steps + install offer | 254-306 | ~4,000 | KEEP | 0 |
| 2d gridmatic GAR / borrowed tree | 307-319 | 2,200 | work-only → `profile-only: work` (home only) | 2,200 home |
| 2d isolation-guard catalogue | 320-336 | 8,223 | TIGHTEN to a rule table; MOVE measurements to docs; l.336 DUPLICATE of l.477 — G | 5,500 |
| Step 2-FALLBACK | 350-392 | 1,572 | ONDEMAND (repo cannot host worktrees) | 1,300 |
| Step 3 plan gate | 393-456 | 12,474 | TIGHTEN — measured 4,587 on l.415-441; l.397/399 repeat each other; zsh `--folder` history l.427 MOVE | 6,000 |
| Step 4 implement: comment rule | 464-468 | 1,916 | DUPLICATE (every profile's `.claude/CLAUDE.md` "Do not add comments to code") — keep 2 lines | 1,500 |
| Step 4: Terraform harness bullets | 470-474 | 2,738 | ONDEMAND (Terraform repos only) | 2,300 |
| Step 4: installer scratch-HOME bullet | 475-486 | 3,322 | ONDEMAND — G | 2,800 |
| Step 4: task-list para, `tools/` bullet | 459, 487 | ~1,600 | TIGHTEN + FIX (F8) | 700 |
| Re-auth gate | 490-512 | 3,632 | KEEP (safety); TIGHTEN l.509 only | 400 |
| 5a commit (staging, signing, gpg) | 519-544 | 5,445 | DUPLICATE autopilot Step 2 l.453-473 (exact); MOVE measurement narrative — G | 3,000 |
| 5b description | 545-556 | 3,128 | TIGHTEN; l.549 "1,100 words" history MOVE | 1,600 |
| 5c, 5e diagram/swarm | 557-580 | 3,849 | FIX (F1) + TIGHTEN | 1,500 |
| 5d re-print, 5f hand-off | 561-564, 581-592 | 2,498 | TIGHTEN | 600 |
| Important Rules | 593-603 | 3,888 | DUPLICATE: R1 (1,515) restates 5f; R6 = Step 4; R8 (880) = re-auth gate; FIX (F3) | 2,200 |

### fix-linear (101,438 B; home copy 103,727 B)
| Section | Lines | Bytes | Class | Est. saved |
|---|---|---|---|---|
| Title, flag table (no YAML frontmatter) | 1-21 | 2,657 | TIGHTEN; add a `description:` (listed today as "Fix — Linear Ticket Implementation") | 500 |
| Step 0 + checklist + autopilot + amend | 22-87 | 8,598 | same as fix-freeform rows | 3,200 |
| Arm the phone | 88-105 | 3,685 | TIGHTEN + FIX (F5, F6) — measured | 2,375 |
| 1a, 1b, 1c | 108-127 | 1,596 | FIX 1b (F4); 1c KEEP (pinned) | 0 |
| 1d closed-ticket check | 128-160 | 3,305 | TIGHTEN | 1,000 |
| Step 2 intro + 2a-2e | 161-305 | 11,902 | TIGHTEN; 1d re-stated at l.170, l.434-436 and l.501-503 | 2,800 |
| 2f install + GAR (l.318-329) | 306-330 | ~3,600 | GAR work-only → `profile-only: work` | 2,307 home |
| 2f guard catalogue (PLAT-2528/2460 examples) | 331-348 | 8,795 | as fix-freeform — G | 6,000 |
| 2-FALLBACK | 349-393 | 1,601 | ONDEMAND | 1,300 |
| Step 3 ticket fetch 3a-3g | 394-498 | 9,469 | TIGHTEN (3c tool-name probing, 3d backstop, 3g Notion probing) | 3,000 |
| Step 4 plan (gate restatement, freshness, ticket claims, plan gate) | 499-579 | 15,669 | TIGHTEN + FIX (F7); plan-gate block as measured in fix-freeform | 8,500 |
| Step 5 implement | 580-609 | 9,726 | as fix-freeform Step 4; l.589/591/593 work-specific (`apps/iam`, `tlaloc-env`, 1.11.4 pin) | 5,500 |
| Re-auth gate | 610-632 | 3,560 | KEEP (safety) | 400 |
| Step 6 commit/description/hand-off | 633-680 | 11,896 | 5,404 commit DUPLICATE autopilot (G); l.675 DUPLICATE autopilot l.447 | 5,000 |
| 6e/6f | 681-698 | 3,226 | FIX (F1) + TIGHTEN; odd "6e/6f" numbering under items 1-4 | 1,500 |
| Important Rules | 699-708 | 2,405 | R7 DUPLICATE of the gate | 900 |

### ping (18,983 B; home copy identical)
| Section | Lines | Bytes | Class | Est. saved |
|---|---|---|---|---|
| Frontmatter, intro, Step 0, Step 1 | 1-46 | 2,910 | KEEP | 100 |
| Step 2 write the message | 47-65 | 3,718 | TIGHTEN l.58 (1,360, URL resolution internals); l.60 (906) DUPLICATE of autopilot Step 4b | 1,600 |
| Worked examples | 66-99 | 986 | KEEP (highest value per byte) | 0 |
| Step 3 send | 100-127 | 3,064 | TIGHTEN l.120-126; heredoc/redirect reason told 3 times (l.110, 118, 175) | 1,400 |
| What a Ping Opts Into | 128-144 | 2,180 | TIGHTEN + FIX (F6) | 1,100 |
| Answering From the Phone | 145-156 | 1,967 | TIGHTEN — measured | 1,484 |
| Step 4, When Another Skill Calls | 157-168 | 1,521 | TIGHTEN + FIX (F9) | 400 |
| Important Rules | 169-180 | 2,637 | DUPLICATE of Steps 2-3 (75 words, transport, stdin) | 1,200 |

## 2. The 8 highest-value findings

1. **Duplication: fix-freeform is 70% fix-linear.** A paragraph matcher found 84 exact paragraphs (42,434 B) and 30 near copies at ratio ≥0.85 (20,784 B). That is 63,218 of fix-freeform's 89,621 paragraph bytes. A run loads only one fix skill, so this costs maintenance and drift, not per-run context. F3, F7 and F8 are drift. The duplication with autopilot does cost context, because autopilot loads into the same session: fix-linear repeats 6 autopilot paragraphs exactly (4,762 B) and 12 nearly (5,010 B). Those are the commit step (fl:639-659 = autopilot:453-473) and the re-auth gate.
2. **Plan gate (ff:393-456, fl:505-576), ~12.4 KB each.** Item 5 plus the seven paragraphs after it explain one four-step procedure. Measured on ff:415-441: **6,350 B → 1,763 B**. All checkers pass on the rewrite (§4). ff:397 and ff:399 both state "plan mode is one way to get it, and the wrong one".
3. **Isolation-guard catalogue (ff:320-336 8,223 B; fl:331-347 8,795 B).** It is mostly measurement narrative: "Measured nine ways…" (ff:330, 1,756 B) and "reading it as one cost a ticket" (ff:322). The useful content is about eight refusal → remedy pairs. Example, ff:334 rewritten with every regex in check-worktree-home-rule.py satisfied: **1,643 B → 487 B**.
   - Before (opening): "**A redirect's path operand must be written out literally, because a variable there is refused.** The redirect just prescribed is the form that works, and the obvious way to issue six of them is to hoist the directory into a variable — which the guard refuses. Measured from inside a worktree, against the tokenless `help` subcommand…" (and 1,300 B more).
   - After: "**A redirect's path operand must be written out literally.** `S=<dir> && ~/.claude/scripts/gitlab-api.sh help < $S/f1.md` is refused with *names git in a form too complex to verify*, and the same command with the path spelled out runs. No `git` appears in that command: `gitlab-api.sh` carries the word in its filename. The assignment is not the trigger and neither is the redirect, and a variable passed as a positional argument runs. Spell out that one operand and keep the redirect."
4. **Arm the phone (ff:95-112, fl:88-105).** It carries two incident narratives (ff:99) and a stale mechanism claim (F5, F6). Rewritten: **3,703 B → 1,300 B** (fl: 3,686 → 1,311). The rewrite keeps every rule: same batch as the publish, also on `--autopilot false`, skip when armed, failure never fails the run, tick with the outcome, `/ping` token as a body hint. After (core): "**Arm early because the latch is asymmetric.** Until a ping succeeds, `notify.py` drops this session's turn-end notifications as `skip: session not armed`. Arming early costs one notification the user can ignore; arming late loses every event before the latch, and they cannot be recovered."
5. **ping "Answering From the Phone" (ping:145-156).** Three rules sit under 1.5 KB of rationale. **1,968 B → 484 B**. After: "Remote Control, not this skill, lets the user answer a prompt from their phone. Every session normally connects at startup (`remoteControlAtStartup`), but this skill can neither start the connection nor read its state." Then three bullets: never claim the session is answerable; never put "run `/remote-control`" in a ping; `/ping off` disconnects nothing.
6. **Home copies carry work-only content.** The gridmatic-dev GAR / borrowed `node_modules` block (ff:307-319, fl:318-329) is in home_darwin byte for byte. Wrapping it in `<!-- profile-only: work -->` in both work copies and deleting it from home passed `check-transform.py check`, check-worktree-home-rule and check-transform-sections on a scratch copy. Home saves 2,200 B (ff) and 2,307 B (fl). **Caveat:** the re-auth gate (ff:507 "Step 2d", fl:627 "Step 2f") still cites "the borrowed `node_modules` tree", so reword that clause or the home copy points at nothing. fix-linear also has work-specific examples at fl:337, 339, 529-531, 589, 591 and 593 (PLAT-2528, `tlaloc-env`, `terraform/gridmatic-dev/iam`, `TEMPORAL_CLOUD_API_KEY`, 1.11.4). fix-freeform already words the same paragraphs generically, so copy fix-freeform's text. That needs no markers and also shortens the work copies.
7. **ONDEMAND sidecars are mechanically available.** install.sh:288-300 and :588-590 link each skill directory as a whole (`~/.claude/skills/fix-linear -> profiles/<p>/.claude/skills/fix-linear`), so a new file beside SKILL.md installs with no installer change. `changes-description/measure.py` and `security-audit/resources/` are precedents. Candidates, read only when the path fires: Terraform harness (ff:470-474, 2,738 B), installer scratch HOME (ff:475-486, 3,322 B, G), 2-FALLBACK (1.6 KB), guard catalogue detail (G). Keep these inline, because they are safety-critical: the escalation checks (2b), the re-auth gate, the staging/signing prohibitions and the plan-gate rule. A shared file across both fix skills would sit at `~/.claude/skills/<one skill>/x.md`; reflect-week → reflect-self/context is a precedent for cross-skill reads. A `skills/_shared/` directory would be linked as a pseudo-skill, so avoid it.
8. **Comment rule and Important Rules repeat other text.** ff:464-468 (1,916 B) restates the global "Do not add comments to code" rule, which is in every profile's `.claude/CLAUDE.md`. The skill-specific part is two sentences: no ticket or request references, and a comment-dense file is no exception. Important Rules R1 (1,515 B), R6 and R8 (880 B) repeat 5f, Step 4 and the re-auth gate. The signing checker requires that the signing rule does not appear in Important Rules again.

## 3. FIX findings (each verified against the cited lines)

- **F1 — `--branch default` with autopilot leaves the requested diagram and review with no owning step.** ff:559 and ff:567 ("On an autopilot run this step is autopilot's"), the 5c/5e headings (run only on `--autopilot false`), fl:675 ("Do not run `changes-diagram` or `review-code` yourself on this path") and fl:681-683 all say autopilot runs them. autopilot:447, :510, :795 and :1166 say the fix skill already ran them on `--branch default`, and skip Steps 5b/8b. Neither step list runs them; only the flag checkpoint in autopilot Step 4 tells the run to produce a missing one. Decide which side owns this path and change the other.
- **F2 — Commit ownership is contradictory.** ff:539 and fl:655 say "on the runs where this skill commits at all, which is whenever the user asks it to", and fl:701 says "commit when asked". But ff:589, fl:679 and autopilot:39 say that at hand-off "the commits already exist", and autopilot then starts at Step 2, "Commit" (autopilot:449-451). A run cannot tell whether to commit before the hand-off, and commit-msg can run twice.
- **F3 — ff:595 says "see **Delegation** above".** No Delegation section exists: grep finds the word only on that line.
- **F4 — fl:118 says "Store `$ARGUMENTS` (trimmed, uppercased) as `TICKET_ID`".** fl:20 says to strip the flags first and take the remainder. Read literally, `PLAT-1 --diagram` becomes the ID.
- **F5 — ff:101 and fl:94 say the turn-length floor still applies after arming.** notify.py:1429-1437 checks `min_turn_seconds` only when the session is unarmed and `only_when_armed` is false. ping:137 correctly says "No turn-length floor applies" after a ping.
- **F6 — Three places say an unarmed session sends nothing.** ff:99 and fl:92 say "every turn end, permission prompt and failure … reaches nobody", and ping:136 says "Before any ping, the session is silent … however stuck it got". `notify_when_blocked` is true in the notify.py defaults (:90) and in all four `notify.json.example` (l.20). notify.py:1425-1427 with `BLOCKING_KINDS = {question, permission}` (:112) sends those while unarmed. ff:437 and fl:560 already say this, so ff:99 contradicts its own file.
- **F7 — fl:472 and fl:493 say "you may not enter plan mode (Step 4)" and "before entering plan mode".** fl:509-511 say "Do not use plan mode at all" and "never call `EnterPlanMode`".
- **F8 — ff:487 and fl:607 say "exactly as the installer bullet below already requires".** The installer bullet is above them, at ff:475 and fl:596.
- **F9 — fl:523 says "the per-path rule in `fix-freeform` Step 1b applies here in full".** fix-freeform is not loaded in a fix-linear run, so the rule is out of reach. fl:523 restates two of its traps; the others (the `HEAD` >7 days rule, the both-directions log test) are missing.
- **F10 (low) — ping:159 gives "`~/.claude/notify.json` absent or still full of `REPLACE_ME`" as the usual cause of the *no session id* warning.** That warning comes from an empty `CLAUDE_CODE_SESSION_ID`/`CLAUDE_SESSION_ID` (notify.py:1767-1772, 1820-1822). `REPLACE_ME` makes the sender fail instead (notify-send.sh:31, notify.py:811-813), which is the failed-send case one sentence earlier.

## 4. Pinned wording

| Checker | Pins in these files |
|---|---|
| check-commit-signing-rule.py | Slice from `### 5a. Commit message` (ff) and `1. Invoke the \`commit-msg\` skill` (fl), plus autopilot Step 2. Requires `commit.gpgsign=false`, `--no-gpg-sign`, "repository's own configuration", "re-auth gate", "cannot run gpg", "red herring", `gpg.format=ssh`, unsigned-prints-no-error, `%G?`/`%GS`. Neither spelling may appear outside the slice, so no copy in Important Rules. |
| check-staging-rule.py | Same slices. Requires the four forbidden spellings plus `git add -- .`, `git add -- <paths>`, "immediately before", and a fenced `status --porcelain --untracked-files=all`. Requires the claims "never … fold … into a commit", "ignore rule … invisible", and paths-not-content. |
| check-worktree-home-rule.py | Catalogue = first "isolation guard" match to the next heading. Requires the HOME= entry (three forms, "injecting git configuration", ExitWorktree `action: "keep"`, EnterWorktree, wrapper rejected), the "No single construct is the trigger" entry (5 regexes), and the redirect-operand entry (5 regexes, the adapter this profile ships). Requires the installer bullet `- **Running the repo's own installer` with a fenced recipe. |
| check-stdin-body-rule.py | ping: a quoted heredoc and a `< <scratchpad>/` redirect on `notify.py`, plus "reads the text of the whole command". ff and fl (GUARD_DOC): the guard-reads-text sentence and the file form. |
| check-run-checklist.py | fl Step 1c: the paragraph from "The branch name carries exactly one identifier…" to `### 1d.` must contain four exact phrases. Every gating flag (`--review`, `--diagram`, `--merge`, `--claim`, `--iac`, `--branch-mode`) must be named by some SKILL.md that mentions run-checklist.py. |
| check-transform-sections.py | `## Step 6: Close Out the Run` (ff) and `## Step 7: …` (fl), and the "you can close this session" line, in every profile with its own skills. The ticket-filing paragraphs sit inside a home section in home and are absent from both work copies. Renumbering steps breaks this. |
| check-review-code-git-shape.py | Names "fix-linear 6f, fix-freeform 5e" as callers in its rules text only. |

Measured: the four §2 rewrites and the GAR profile-only move were applied to all three profile copies of a scratch tree. These checkers passed unchanged: worktree-home, stdin-body, commit-signing, staging, plan-gate, transform-sections, run-checklist (1,265 checks), and `check-transform.py check`. `tests/run-all.sh` was run on a pristine copy and on the edited copy. Both failed the same 7 checkers, which need repo-root files the scratch tree lacks (install.sh, tools/, root CLAUDE.md). The edits added no new failure.

## 5. Realistic total saving and quality risks

| File | Bytes | Conservative (no checker edits, no sidecars) | Aggressive (G rows + ONDEMAND) |
|---|---|---|---|
| fix-freeform | 92,599 | ~24 KB (26%) | ~37 KB (40%) |
| fix-linear | 101,438 | ~32 KB (32%) | ~46 KB (45%) |
| ping | 18,983 | ~5 KB (26%) | ~7 KB (38%) |
| home copies, extra | — | +2.2 KB ff, +2.3 KB fl (GAR section) | same |

Per run, a fix-linear autopilot run loads fix-linear + autopilot (216 KB) + ping. Conservative cuts about 37 KB of that, roughly 11%. The aggressive path removes most of the 9.8 KB loaded twice through autopilot. Merging the two fix skills saves no per-run context, but it removes the drift class behind F3, F7, F8 and F9.

Quality risks:
- **Narrative is what the checkers defend.** Many sentences exist because a mutation passed a looser pin. Cutting G text without editing the checker fails CI. Editing the checker drops regression cover that was measured, not assumed.
- **Rare-path rules may be dropped.** An agent that must open a sidecar may skip it. Keep safety rules inline: the Terraform escalation, the re-auth gate, the staging/signing bans, the plan gate, and the "never end the turn between publish and question" rule.
- **Examples may go with the narrative.** Worked examples (ping:66-99) and exact error strings (`invalid_rapt`, `ERR_PNPM_FETCH_403`, "too complex to verify") are what let an agent match its situation. Keep them; cut the history around them.
- **Fix F1 and F2 before tightening.** Tightening contradictory text hides the contradiction.
