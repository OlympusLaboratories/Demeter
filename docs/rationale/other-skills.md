# Other skills: history and measurements

Moved verbatim out of `profiles/<profile>/.claude/skills/{fix-feedback,pause,unpause,workflow-resume,reflect-week,changes-branch,commit-msg}/SKILL.md`. Each section names the skill and the heading whose rule it explains, and holds the paragraphs as they read in the work profile before they were cut or tightened. The examples in the `reflect-week` sections use placeholders. Where the home copy of `fix-feedback` said something different, its paragraphs follow under `fix-feedback (home copy)`; every other home copy said the same in forge vocabulary. Where a paragraph here disagrees with the skill, the skill is right: some were cut because they were wrong. Read the section before you change that rule.

## fix-feedback: Feedback — Review Feedback Handler

**The argument decides what is *fetched*, never what is *seen*.** Both modes build the queue from every unaddressed source they can reach, so an empty thread list can never read as "nothing to do" while the conversation holds confirmed findings. That used to be false: Mode A's queue was a filter over the fetched discussions alone, so handing this skill the URL after a `review-code` swarm discarded every confirmed finding and the run reported a clean review. It happened twice, and the second time is the one worth remembering. On the first, the merge request had no unresolved threads, so Step 4 said "nothing to work through" and stopped — four findings survived only because the run re-read the mode table and switched by hand. On the second, the merge request carried **one** unresolved thread from the forge's own reviewer, so the queue was not empty and nothing stopped: it produced a queue of exactly one item and read as a normal, healthy round, with 17 of 18 confirmed findings dropped and nothing anywhere saying so. An empty queue at least stops. A queue of one does not.

**This skill has no `--branch` flag, and that is not an inconsistency with `fix-linear` and `fix-freeform`.** Those two decide *which branch the work lands on*, which is a question only an unstarted change has. Here the branch is already chosen — it is whatever the merge request under review was opened from — so the only question left is whether to check it out in a worktree or in place, which is what the tokens above answer.

## fix-feedback: Autonomous Mode (`--autonomous`)

- **Nothing to work through** — no MR URL and no feedback in the conversation (mode selection above).
- **The argument is not a valid GitLab MR URL** (Step 1).
- **An in-place checkout fails because of uncommitted changes** (Step 2c, escape hatch). Never force-checkout, never stash, never discard. This is the only gate here that can destroy work the user has not committed, and it is the whole reason this flag is not simply "yes to everything".
- **Every source empty** — no unresolved threads *and* nothing from the conversation sweep (Step 4). An empty thread list alone is not this gate.

## fix-feedback: Step 2c: Set Up the MR Branch (Mode A)

1. **Already on it?** Run `git branch --show-current` — if it already equals `SOURCE_BRANCH`, pull latest and skip to Step 3:
   ```bash
   git pull --ff-only
   ```
2. **Existing worktree?** Run `git worktree list --porcelain` — if `SOURCE_BRANCH` is already checked out in a worktree, enter it with the `EnterWorktree` tool (`path:` = that worktree's path) and skip to step 5 (no dependency install needed — it already has them).
3. **Fetch the branch:** `git fetch origin <SOURCE_BRANCH>`
4. **Add and enter a worktree** at `.claude/worktrees/<SOURCE_BRANCH>` (run from the repo root):
   ```bash
   git worktree add .claude/worktrees/<SOURCE_BRANCH> <SOURCE_BRANCH>
   ```
   If the branch only exists on the remote, use `git worktree add .claude/worktrees/<SOURCE_BRANCH> origin/<SOURCE_BRANCH>` to create a local tracking branch. Then call the `EnterWorktree` tool with `path: .claude/worktrees/<SOURCE_BRANCH>` to move this session into it.
5. **Update to latest:** `git pull --ff-only`. If this fails (local commits diverge), warn the user but continue — the branch is still usable.
6. **Offer to install dependencies** — a fresh worktree has none. Detect the package manager (npm/yarn/pnpm/bun/uv/poetry/pip/go/bundler/cargo) from the lockfile present and offer to run its install command; wait for the user's approval before running it. Skip this if you reused an existing worktree in step 2.
   - **Under `--autonomous`: just install it.** Detect the package manager the same way and run its install command without asking. The install is confined to the worktree, is undone by deleting it, and nothing downstream works without it — there is no judgment here worth a round trip.

The interactive offer in item 6 was later removed. The `--autonomous` reasoning holds in every mode, so the skill now installs without asking on every run; see `fix-linear: 2f. Install dependencies` in [fix-skills.md](fix-skills.md).

**`--autonomous` does not relax the dirty-tree stop.** An autonomous run that hits uncommitted changes here does exactly what an interactive one does: it stops. It never force-checks-out, never stashes, never discards, and never "saves" the work to a branch of its own invention. This is the one failure in the whole skill that can destroy work the user never committed, and it is why the flag is not "yes to everything" — ping the user (Autonomous Mode → Escalating) and wait.

## fix-feedback: Step 1B: Gather Feedback from the Conversation (Mode B)

**Never present one source while silently dropping the other.** The user invoking this skill with no argument is saying "work through my feedback", not "work through one of the two piles you happen to be holding" — they should not have to name where a finding came from to get it fixed. A queue that omits live MR threads costs them a round trip to ask for the obvious, and risks the omitted threads being forgotten entirely. If an earlier Mode A run is in context, say in one line which of its threads are still open and fold them in.

When Mode B carries MR threads, Steps 2c and 7b are **not** uniformly skipped — see the note after the field list.

## fix-feedback: The conversation sweep

A swept finding has **no thread ID** until Step 3b posts it, exactly as in Mode B, and that absence is what tells Step 3b which items to post and Step 7b which treatment each one gets. Nothing about that mechanism is mode-specific; it was simply unreachable from here, because this step used to build its queue from the fetched discussions alone.

**Never present one source while silently dropping the other.** Step 1B states that rule for Mode B, and it was always the rule for both — it was scoped to the wrong mode. A user who hands this skill a URL is saying "work through the feedback on this change", not "work through the half of it that happens to be on the forge". They should not have to know which pile a finding landed in to get it fixed.

## fix-feedback: 3b.3 Show what will be posted and ask once

**Under `--autonomous`, post them all and do not ask.** Still print the list above, unchanged — an autonomous run's transcript is the only audit trail it leaves, and a batch posted silently is one the user cannot check afterwards. Then go straight to 3b.4. Asking here is precisely the gate the flag exists to open: the user pre-authorized the batch when they invoked the skill.

## fix-feedback: Step 5: Load Full Context for the Selected Thread

1. **Display the full thread** — show the complete initial comment and all replies with authors, so nothing is truncated.
2. **Show the relevant code** — if it's an inline comment, display the surrounding diff hunk from the MR changes fetched in Step 2c. If the file exists locally, also read the current local version of the file around the referenced lines using the `Read` tool so you can see the latest state (the MR diff may be outdated if commits were pushed since the comment was written).
3. **Identify what the reviewer is asking for** — summarize the reviewer's request/suggestion in one sentence.

## fix-feedback: 6c. Ask the user for a decision

Still print the whole Step 6b block before acting. The reasoning is what the user reads later to judge whether the run was any good, and a decision that appears without it is indistinguishable from guessing.

**"Discuss" is not available to an autonomous run.** There is nobody to discuss with. If you cannot reach one of the three verdicts from the code itself, that is an **escalation**, not a discussion — ping the user (Autonomous Mode → Escalating) with the specific question, and leave the thread unreplied and unresolved. Do not quietly downgrade an unsettled question into a **Reject** to keep the queue moving: a Reject is an assertion that the reviewer is wrong, and asserting it because you could not tell is worse than asking.

## fix-feedback: If applying changes (fully or with modifications):

The send below now goes to the agent ID and not to the name. The reason is in [Why a message goes to the agent ID](fix-skills.md#why-a-message-goes-to-the-agent-id).

1. Make the code changes through the implementer agent. Load `SendMessage` with `ToolSearch` (`select:SendMessage`), and send `implementer` the finding, its file and line, and the change. If no `implementer` answers, spawn one: the `Agent` tool with `subagent_type: "general-purpose"`, `model: "opus"`, `effort: "high"` and `name: "implementer"`. Give it the worktree path, the run checklist's `plan_page` URL if there is one, and the current diff. Its prompt forbids git writes, pings and code comments, names the `ponytail` skill, and carries the two rules below. Read `git diff` when it returns. When this skill already runs inside a subagent, or the `Agent` tool is unavailable, make the changes yourself with `Edit` and say so in one line. **Add no comments while doing it** — not the reviewer's point, not why the code now looks this way; that goes in the drafted reply, not the source.
   - **When the change is to a test, re-prove the test.** A green run says nothing about whether an assertion still fires. Temporarily reintroduce the defect the test guards, confirm it fails, then restore — and if the finding was that the assertion was weak or vacuous, also demonstrate the assertion now executes (flip the guard to its negation and read the real count out of the failure message). Report both results; "tests pass" alone is the weakest possible evidence for a change whose entire purpose is making a test stronger.
   - **Never `cd` inside a Bash call.** The working directory persists between calls, so a `cd sub/dir && …` leaves every later command resolving paths against that subdirectory, and the next one fails with a bare "No such file or directory" that reads like a missing file. Use repo-relative paths from where the session already is.
2. Show the user what was changed.
3. **Run the repo's own checker for whatever you touched** before reporting done — a docs change that adds cross-page links can break an anchor checker that CI runs (in this repo, `node apps/portal/scripts/check-docs-links.mjs`). Prefer invoking the underlying tool directly: `pnpm`/`npx` are often not on `PATH` in this shell, while `mise exec -- node …` is.
4. If the change was modified from the original suggestion, draft a reply for the comment thread explaining what was done differently and why.

## fix-feedback: Step 7b: Offer to Post the Reply (any item with a discussion ID)

If the user says **yes**, post the reply using the discussion thread ID saved from Step 3.

The `discussion_id` is the thread ID from the discussions fetched in Step 2.

**The plain `reply-to-thread` subcommand takes the body as a shell argument, and this step does not use it.** It needs the reply wrapped in single quotes, which cannot contain an apostrophe, so it forced a choice between rewording a draft the user had just approved and letting a backtick run as a command substitution. Neither belongs in a reply somebody has already read and agreed to. The stdin subcommand removes the choice, so no apostrophe rule applies on any path any more.

Do not ask. Post the drafted reply with either stdin form from the step above:

**Do not fall back to the plain `reply-to-thread` subcommand when the heredoc is refused** — take the redirect instead. Its body argument would need the reply rewritten to survive single-quoting, and that matters more here than interactively: nobody is proofreading an autonomous draft, so a silent rewording would never be caught.

## fix-feedback: Step 8: Offer to Continue

After resolving one thread, offer to address the next unresolved thread. Loop back to Step 5 with the next thread if the user agrees.

## fix-feedback: Important Rules

1. **NEVER auto-apply suggestions — `--autonomous` is the single sanctioned exception.** By default, always analyze and present your assessment first and let the user decide; the whole point of this skill is to think critically, not to blindly accept reviewer feedback. The flag does not suspend the thinking, it only removes the user from the loop: Step 6b's assessment and Recommendation are still produced in full and still printed, and under the flag that Recommendation becomes the decision instead of a proposal awaiting approval. An autonomous run that applies a reviewer's suggestion without first arguing it through has broken this rule exactly as badly as an interactive one would.
2. **Never write to GitLab unasked — `--autonomous` is the single sanctioned exception.** Interactively there are exactly two writes and both are gated on an explicit yes in chat: Step 3b posts unique swarm findings as new comments (one approval for the batch), and Step 7b posts a drafted reply into a thread (one approval per reply). Under the flag the user **pre-authorized the batch** when they invoked the skill — a grant they gave, which is a different thing from the agent concluding on its own that a write is fine. The flag opens Step 3b, Step 7b, and the resolutions in Step 7c, and **nothing else**: never edit the MR description, never post a reply you have not written into the transcript, and — autonomous or not — **never commit and never push**. This skill fixes and replies; committing and pushing belong to whoever called it. That boundary erodes silently, so treat any urge to "just commit it so the thread can be resolved" as the bug it is.
3. **NEVER resolve threads — except under `--autonomous`, and never on a Reject.** Interactively, thread resolution is the user's action in the GitLab UI after they've posted their reply or pushed changes, and this skill never performs it. Under `--autonomous`, Step 7c resolves a thread once the fix is in place and the reply is posted — the **Apply** and **Modify** outcomes only. A **Reject** stays open, always: nothing changed in the code, and the human reviewer has to see the disagreement and decide whether it stands. An escalated thread stays open too.
4. **Be honest in your assessment.** If the reviewer is right, say so. If they're wrong, explain why clearly. Don't just side with the MR author.
5. **Consider codebase context.** When evaluating suggestions, look at how similar patterns are handled elsewhere in the codebase using `Grep` and `Read`. Consistency matters.
6. **Keep replies concise.** Drafted replies should be 2-5 sentences. Long replies in code review threads are rarely read.
7. **Use the local codebase.** The user is expected to have the MR branch checked out locally. Use `Read`, `Grep`, and `Glob` to explore the actual code — don't rely solely on the diff from the API.
8. **No comments in the code.** When you apply a change, add no explanatory comment, docstring, or note recording what the reviewer asked for — a reviewer reading the next diff does not need the last review narrated back at them. That belongs in the drafted reply. Machine-read directives (linter suppressions, build pragmas, a doc-comment CI requires) are program input, not commentary, and stay allowed.
9. **Nothing this skill posts says where the feedback came from.** Not in a finding body, not in a drafted reply, not in a resolution note: no robot glyph, no skill name, no "automated review", no "AI", no "swarm", and no agent referring to itself. A finding on a merge request is a review note from the account that posted it, and that account is who is accountable for it to whoever reads the thread — a body that hands the point off to a tool invites the reader to discount it and tells them nothing they can act on. The single exception is 3b.4's `<!-- review-note:<dimension> -->` marker, which exists because 3b.2 and 3b.5 have to find the comment again on a later run and which no reader ever sees. **The chat side is not covered**: Step 4 still tags an item `— review-code: correctness` in the terminal, where provenance is the user's own record of their own run.
10. **A body never travels as a shell argument. A heredoc and a file are equally correct.** `create-diff-comment` takes a `<body_file|->` and `reply-to-thread-stdin` reads standard input, so on both calls the script collects the text itself and the shell never touches it; there is nothing to choose between the two forms on safety. What there is to choose between them on is the worktree isolation guard, and that is why both have to stay available: **the guard reads the text of the whole command, heredoc body included**, and refuses one that feeds a script outside the worktree any text naming `git` — even though nothing in that text executes. A review of a repository whose subject is `git` is almost entirely comments about `git`, so on those repositories the heredoc is refused for most findings and most replies, and the file is accepted. This rule used to ban temp files outright and mandate the heredoc, which left a worktree-isolated autonomous run with no sanctioned way to post at all; one did it with a file five times in direct violation of the file it was following, and was right to. The ban it replaced had the correct reason attached to the wrong form. The plain `reply-to-thread` subcommand is the form the rule is actually about, and no step calls it.

## pause: Step 3: Write the State File

Outside every repository, deliberately. In-repo state is the wrong place — `git/ignore` covers only `**/.claude/settings.local.json`, so a file under a repo's `.claude/` shows up in `git status` and can be committed by accident.

**A name is claimed, not written over.** Two runs outside every repository both have `none` for the repository. With one branch name they would share one file, and the second pause would remove the record of the first run. `ln` fails when the name exists, and the check and the claim are one operation, so two sessions that pause together cannot both win. `mv -n` was not used, because its exit status for a name that exists differs between systems. A resumed run has another session id but keeps its checklist url, so the url decides first.

## pause: Step 4: Arm the Return, If It Should Be Armed

**Any other window is the user's call: ping and stop, and say which window it was.** A `weekly`-group window can be days from its reset — measured at six on this plan — so a return armed there is an abandonment with a timer on it rather than a pause, and whether to park work that long belongs to the user. The same goes for a pause taken with **no** window meter in the cache at all, which is the ordinary state on a plan exposing no session window: there is no `resetsAt` to wait on, so there is nothing to arm and the ping is the whole of the hand-over. Key this on the meter's `group` rather than on an id, so a plan that renames or adds a window does not leave this step reading a meter that is not there — the defect `autopilot` Step 0c carried for six filings.

`quota.py wait` compares the clock with the reset time and asks no provider while it waits, so a closed editor or a suspended laptop cannot leave it waiting.

## pause: Step 5: Ping and Report

A ping that says "paused, will resume" while infrastructure sits half-applied has actively misled the user.

## pause: Keeping the journal

A run that journals as it goes can pause with one atomic write. A run that does not has to compose the whole file from an almost-empty window, which is the failure this skill exists to prevent.

## pause: Important Rules

1. **A truncated state file is worse than none.** Write identity, `next_action` and the ledger first; enrich only if budget remains. Write by temp-file-and-rename so a partial write never replaces a good file.
2. **Stop watchers and swarms; do not merely list them.** An armed monitor un-pauses the pause.
3. **Never park in a "never park" state**, and never park during implementation — stop and ping instead.
4. **Inline anything that lives in the scratchpad.** It is session-scoped and gets reaped — the decision ledger and the run checklist's items both.
5. **Record the checklist's update hash, not just its url.** The url says where the page is; the hash is the only way to write to it again.
6. **Never record `cleanPrefix`** as authoritative, and never record Workflow agent prompts.
7. **Disarm auto-merge before pausing.** It fires on green whether or not you are there.
8. **Never discard or stash the user's uncommitted work** to make the tree tidy for a pause. Record it instead.
9. **The ping leads with the hazard**, if there is one.
10. **Release the merge queue before parking.** A parked run holding a place blocks every change request behind it, and its own change request stays open, which is the one state a prune cannot clear on a signal. Releasing twice is safe. After an infrastructure apply a run that holds the mutex keeps it instead, for the reason in [the merge claim section](agents-skills-1.md#the-merge-claim-was-an-eventually-consistent-label-and-five-tickets-were-one-wrong-primitive).

## unpause: Step 1: Load, and Check It Is Still Real

A state file nothing expires is a loaded gun: it describes a run that was real once, and acting on it does damage that looks like diligence.

## unpause: Step 2: Get Into the Right Place

This section was written for the rule, not moved out of the skill. `autopilot`, `fix-linear` and `fix-freeform` were split into a main file and step files on 25 December 2026. The split changed the paths that `unpause` names to step files, and nothing told a resumed run to load the main file. A new session could then act on `merge.md` without the rules that hold for the whole run, such as the approval gate. This was read from the text, and no failed resume was observed.

**It is a `Skill` call and not a `Read`.** Claude Code keeps the start of an invoked skill when it summarizes a session, and the 14,000-character budget of a main file is under [the measured limits](autopilot.md#what-a-summary-keeps-of-a-skill). A `Read` gets none of that. The call is made in the recorded session too, because all invoked skills share one limit after a summary and an early one can be dropped whole.

**The text forbids a start because a load looks like one.** With no arguments, `fix-linear` says to ask for the ticket ID and stop, and none of `autopilot`'s three ways in is a resume. With flags, `autopilot` reads them as an amendment.

**Only the skill whose step was recorded is loaded, and only when it is one of those three.** A call to another recorded skill, such as `review-code`, would launch its swarm again. `autopilot`'s rules cover its part of the run, and `close.md` reaches the fix skill's close-out by path. It has to know which fix skill that is, and 4 of the 6 state files on one machine never named it, so `pause` records it.

## unpause: Step 4: Check There Is Budget To Resume Into

- The **window** meter the pause recorded — the one whose `group` is `session` or `weekly` — which is the one that reset. `percent` is quota **used**. **Read it by `group` rather than by the id `session`**, which is the defect `autopilot` Step 0c carried for six filings: this account's cache exposes no `session` meter at all, so a resume keyed on that id has nothing to confirm a reset against and the two halves of the pause disagree about which window mattered. Where the pause recorded no window meter, there was no return to arm and nothing reset — this wake is a hand-invoked `/unpause`, so say so and judge the budget on what the file does carry.
- `weekly` — **re-read it now, not at pause time**, whether or not it was the window that reset. It may have been at 70% when the watcher was armed and 99% by the time it fired, spent by other sessions. Resuming into a dead weekly quota buys one round and a second pause, which is a net loss.
- `scoped:<Model>` — a session at 40% with a model-scoped meter at 100% fails every agent while the headline number looks healthy.
- `spend` — same reasoning.

## unpause: Step 5: Diff the World Against the File

- **The merge queue**: where the state file records that this run was in it, read the queue with `merge-claim.sh queue` rather than assuming. The pause released this run's entry, so it is **not** in the queue now and has to re-join at the back — Step 7 owns that. Report who holds the mutex, if anyone, because that is what the run will be waiting behind. A run that kept the mutex after an apply and is no longer the holder, under the `epoch` that the pause recorded, stops and reports: to join again and merge could land the code after another run undid its infrastructure.
- **The base check is void, whatever it recorded.** A `basecheck=done` taken before the pause was taken under a mutex this run released, so commits can have landed while it was parked. Re-run it under the mutex per Step 9's step 2 — never carry the recorded answer through, which is how a resumed run merges onto a tree no pipeline evaluated.

## unpause: Step 8: Carry On

Two things a resumed run must not do twice:

## unpause: Important Rules

1. **Re-verify, never replay.** Every recorded value is an input to a diff.
2. **Enter the worktree first.** Subagents inherit the session's working directory, so this decides which repository gets reviewed.
3. **A superseded run is archived, never acted on.**
4. **An interleaved wake authorises nothing irreversible** without announcing it.
5. **Re-read weekly, scoped and spend quota**, not just the window that reset.
6. **A partial review is never the answer.** Resume cheaply when the diff held still, re-run in full when it moved, and say which happened.
7. **Never post an apply comment the flag forbids, never re-post one, and never re-publish a published artifact.** `--merge false` holds the apply, and a resumed run is the one place that is easy to miss, because no marker exists to contradict it. The run checklist is read first and then updated in place — a publish to an artifact this conversation has not read is refused anyway, and a fresh session is the normal case here.
8. **Recorded authority stands; recorded evidence does not.** Merge if the flag said so and the re-read gates pass.

## workflow-resume: Step 4: Resume It

**Never pass a `scriptPath` that points at a Workflow snapshot, and this is the one rule here with scar tissue behind it.** A call that passed its script inline leaves a snapshot under `…/<session>/workflows/scripts/`, frozen at the moment it was taken. Resuming through that silently replays whatever version of the pipeline was current *then*, discarding any correction made to the skill since — while the run looks entirely normal. It has already happened in this repo once: a fixed skill was bypassed by a `scriptPath` pointing at the pre-fix snapshot **from the very run it was fixing**. `list` prints that path as `scriptPath`, which is there for the Step 4 diff and is never the path you resume with.

The skill's own `workflow.js` is the opposite and is what you pass instead. It is the only copy of the script, it is the one under version control, and the tool re-reads it on every invocation — so the correction cannot be discarded, because there is no second copy holding the old version. `review-code` names this skill as the one sanctioned user of `resumeFromRunId` precisely because it pairs it with that live script.

**The cache survives that, which is why both halves work.** `resumeFromRunId` keys each agent on its own `(prompt, opts)`. A skill-file edit that does not touch an agent's prompt leaves that agent's key intact and it still replays for free; only the agents whose prompts genuinely moved re-run — and those are exactly the ones the fix was for. So the cache is reused *and* the fix is not discarded.

## workflow-resume: Important Rules

1. **Never re-run a swarm from scratch as a fallback.** If it cannot be resumed or harvested, say that and ask. A silent full-price re-run is the exact outcome this skill exists to prevent.
2. **Never resume through a frozen copy of the script.** Pass the owning skill's live `workflow.js` — never the snapshot path `list` prints. Do not hand-edit `args`.
3. **Never read a partial run as a complete one.** Name the missing agents and what they would have covered.
4. **Never link over a real directory**, and never force a refused link.
5. **Check `repoRoot` before resuming.** A run from another repository reviews the wrong diff and will look entirely plausible doing it.
6. **Yield after launching.** It is a background workflow like any other.

## reflect-week: Step 0: Determine Time Range

**Check the range against the previous report, and cover gaps explicitly.** `ls` the
`reflect-self/context/` directory (Step 1 does this anyway) and compare the newest report's
end date with the start date you are about to use. A user-supplied start date frequently does
**not** abut it. Two cases, both of which belong in the report's header rather than being
silently absorbed:
- **A gap** (prior report ends 08-28, this run starts 09-01): days 08-29→08-31 are covered by
  no report at all. Check whether anything completed in the seam — in one run, two tickets had
  completed there and no report covered them. Name what fell in the gap so it can be
  back-filled.
- **A longer-than-7-day range** (09-01→09-15 is 14 days): say so at the top of the report and
  in the chat response. The snippet's 4-bullet-per-domain cap is calibrated for one week, so a
  fortnight forces real consolidation — don't silently present two weeks as one.

## reflect-week: 3a. Completed Tickets

**`updatedAt` filters on update, not completion — always re-filter client-side on
`completedAt`.** A `state: "Done"` + `updatedAt: <start>` query returns every ticket *touched*
in the range, including ones completed weeks or months earlier (a linked sub-issue closing, an
MR merging, a comment). In one run, 7 of 20 returned tickets had completed
before the window — one of them months earlier. Request `completedAt` in `fields` and drop
anything before the start date, exactly as you already do for `merged_at` on MRs.

## reflect-week: Step 3.5: Fetch Quarterly OKRs from Notion

**Verify the quarter before using the page.** Several OKR pages for one team exist with identical titles, one per quarter, and `notion-search` ranks the wrong quarter first even when the query names the right one. After `notion-fetch`, check the `<ancestor-path>` in the response — it shows `<parent-page ... title="2026 Q3"/>`. If the parent is the wrong quarter, fetch a different result.

## reflect-week: Guidelines

- **Only include peers with meaningful interaction.** A drive-by emoji reaction doesn't count. Look for substantive collaboration: discussion, review, joint problem-solving, coordination.
- **Be specific about the user's role.** The point is to capture what the user contributed to the relationship, not just that they were in the same thread.
- **Skip if no peers found.** If the week's data has no clear peer interactions, skip this step entirely.
- **When Slack context is missing or stale, MR review threads are the fallback peer source.** Run `mr-discussions` (Step 2) over the week's significant MRs and use the non-bot authors. Distinguish a substantive review (an inline question that changed the code) from a bare `lgtm` — write both up if they occurred, but say plainly which is which and note that a bare approval is thin evidence about a working relationship.
- **The fallback often returns nothing at all, and that absence is itself a finding.** Don't quietly move on: merged MRs with no human reviewer are a bus-factor and review-coverage risk worth stating in Evidence Highlights, and they mean every peer profile that week rests on Slack alone. Say so in the profiles rather than implying an MR-review relationship that didn't happen.
- **Do not upgrade an assigned review into an observed one.** When Slack shows someone being *asked* to review (e.g. one colleague asking the user to support another on an MR), that is a commitment, not evidence the review occurred — check the MR's discussions and its state. If the MR is still open with no comments, write the commitment and the missing follow-through plainly, and flag it as something to confirm off-channel before it is cited as mentoring evidence.
- **Keep it factual.** These profiles are raw evidence — save editorializing for the `reflect-peer` skill at review time.

## reflect-week: Important Rules

0. **Matter-of-fact tone. No embellishment.** The snippet is a status report the user posts
   about their own work, so anything that reads as self-promotion reads badly. State what
   shipped and what it does; do not characterize its value. Cut evaluative framing
   ("surfaced", "closed three long-standing gaps", "completing the series"),
   severity adjectives, and counts used as achievement ("10-MR series", "three fixes").
   Write "split `validate` into two checks", not "fixed a subtle bug where `validate`
   conflated two questions". The detailed report (Step 4) is where impact and significance
   belong — keep that analysis out of the snippet entirely.
2. **Deduplicate.** If an MR and a ticket refer to the same work, combine into a single bullet.
3. **Prioritize.** List the most impactful items first within each section.
4. **Be precise and verifiable.** Every claim must be directly traceable to an MR, ticket, or Slack message. Do not paraphrase loosely, guess at details (e.g. service names from truncated descriptions), or editorialize. If an MR description was truncated and you cannot confirm specifics, state only what you know. Prefer linking to the source over describing it. An engineer should be able to scrutinize every bullet and verify it.
5. **Skip empty sections.** If there are no blockers, omit the Blockers section entirely.
6. **Handle errors gracefully.** If a service is unreachable, note it briefly (e.g., "(Linear data unavailable)") and continue with available data.
7. **NEVER modify external state.** Never update MRs or modify tickets.
8. **Output as markdown in chat only.** Do NOT write an HTML file. Print the snippet directly in chat using markdown formatting — bold for headers, italics for domain groups, bullet points for items, and markdown links for MR/ticket references. The user copies directly from chat into Slack.
9. **NEVER use API tokens directly.** If using Bash fallback, always use `~/.claude/scripts/gitlab-api.sh` which reads tokens securely from config.
10. **Always persist the detailed report.** The performance-context report (Step 4) must be written before the snippet is displayed. If writing the file fails, warn the user but still produce the snippet.

## changes-branch: Step 1: Identify Branches

With no argument, determine the current branch and the default branch (usually `main` or `master`).

Prefer the bare `git symbolic-ref refs/remotes/origin/HEAD` and strip the
`refs/remotes/origin/` prefix from the output yourself. The `| sed` / `2>/dev/null` form
above is frequently blocked by permission rules (pipes and redirects can't be verified),
so it stalls on a prompt or gets rejected even outside a worktree.

If `symbolic-ref` fails, fall back to checking whether `main` or `master` exists:

Store the result as `DEFAULT_BRANCH`.

**In a worktree-isolated session, a `$(git …)` command substitution is refused** — the guard can't verify it stays inside the worktree. So no `MB=$(git merge-base …); git diff $MB..HEAD`: run `git merge-base` alone, read the SHA from its output, and paste it literally into the next command. `;`-chaining, a pipe and a redirect from a literal path are each accepted on their own, all measured from inside a worktree, so the substitution is the shape to split rather than every compound command. The two default-branch probes above are still worth running bare, for the separate reason given there — permission rules, not the isolation guard: drop the `| sed` / `2>/dev/null` and run bare `git symbolic-ref refs/remotes/origin/HEAD`, then strip the `refs/remotes/origin/` prefix yourself when reading the output.

## changes-branch: Step 3: Find the Merge Base

Store the result as `MERGE_BASE`.

## changes-branch: Step 4: Generate and Display the Diff

If the diff is extremely large (over 20,000 lines), use `--stat` first to give an overview, then ask the user if they want the full diff or specific files only:

## changes-branch: Step 5: Summarize the Branch Context

- **Branch:** current branch name
- **Base:** default branch name
- **Commits:** number of commits ahead (`git rev-list --count <MERGE_BASE>..HEAD`)
- **Files changed:** count and list from `--stat` output
- **Summary:** 2-3 sentence description of what the changes do at a high level

## commit-msg: 1d. Get the diff stat

(Or `git diff --stat` if nothing is staged.)

## commit-msg: Step 3: Present the Message

Print the suggested single-line commit message inside a code block so the user can copy it. Then offer:

"You can run `/commit` to commit with this message, or edit it as needed."

## fix-feedback (home copy): Feedback — Review Feedback Handler

**The argument decides what is *fetched*, never what is *seen*.** Both modes build the queue from every unaddressed source they can reach, so an empty thread list can never read as "nothing to do" while the conversation holds confirmed findings. That used to be false: Mode A's queue was a filter over `pr-reviews` alone, so handing this skill the URL after a `review-code` swarm discarded every confirmed finding and the run reported a clean review. It happened twice, and the second time is the one worth remembering. On the first, the pull request had no unresolved threads, so Step 4 said "nothing to work through" and stopped — four findings survived only because the run re-read the mode table and switched by hand. On the second, the pull request carried **one** unresolved thread from the forge's own reviewer, so the queue was not empty and nothing stopped: it produced a queue of exactly one item and read as a normal, healthy round, with 17 of 18 confirmed findings dropped and nothing anywhere saying so. An empty queue at least stops. A queue of one does not.

## fix-feedback (home copy): Autonomous Mode (`--autonomous`)

- **Nothing to work through** — no PR URL and no feedback in the conversation (mode selection above).
- **The argument is not a valid GitHub PR URL** (Step 1).
- **An in-place checkout fails because of uncommitted changes** (Step 2b, escape hatch). Never force-checkout, never stash, never discard. This is the only gate here that can destroy work the user has not committed, and it is the whole reason this flag is not simply "yes to everything".
- **Every source empty** — no unresolved threads *and* nothing from the conversation sweep (Step 4). An empty thread list alone is not this gate.

## fix-feedback (home copy): Step 1B: Gather Feedback from the Conversation (Mode B)

When Mode B carries PR threads, Steps 2b and 7b are **not** uniformly skipped — see the note after the field list.

## fix-feedback (home copy): The conversation sweep

A swept finding has **no thread ID** until Step 3b posts it, exactly as in Mode B, and that absence is what tells Step 3b which items to post and Step 7b which treatment each one gets. Nothing about that mechanism is mode-specific; it was simply unreachable from here, because this step used to build its queue from `pr-reviews` alone.

## fix-feedback (home copy): Step 7b: Offer to Post the Reply (any item with a thread ID)

Do not ask. Post the drafted reply using either stdin form from the step above:

`github-api.sh reply-to-thread` takes the body as an optional second argument and **reads stdin when that argument is omitted**, so both a quoted heredoc and `< <scratchpad>/reply-<n>.md` pass the reply through byte for byte — apostrophes, backticks, `$`, all of it. Write the reply as it should read and change nothing for the shell's benefit. That matters more here than interactively: nobody is proofreading an autonomous draft, so a silent rewording would never be caught. For the same reason, **do not fall back to the body argument when the heredoc is refused** — take the redirect and carry on, rather than rewording a draft nobody is going to read.

## fix-feedback (home copy): Important Rules

1. **NEVER auto-apply suggestions — `--autonomous` is the single sanctioned exception.** By default, always analyze and present your assessment first and let the user decide; the whole point of this skill is to think critically, not to blindly accept reviewer feedback. The flag does not suspend the thinking, it only removes the user from the loop: Step 6b's assessment and Recommendation are still produced in full and still printed, and under the flag that Recommendation becomes the decision instead of a proposal awaiting approval. An autonomous run that applies a reviewer's suggestion without first arguing it through has broken this rule exactly as badly as an interactive one would.
2. **Never write to GitHub unasked — `--autonomous` is the single sanctioned exception.** Interactively there are exactly two writes and both are gated on an explicit yes in chat: Step 3b posts unique swarm findings as new comments (one approval for the batch), and Step 7b posts a drafted reply into a thread (one approval per reply). Under the flag the user **pre-authorized the batch** when they invoked the skill — a grant they gave, which is a different thing from the agent concluding on its own that a write is fine. The flag opens Step 3b, Step 7b, and the resolutions in Step 7c, and **nothing else**: never edit the PR description, never post a reply you have not written into the transcript, and — autonomous or not — **never commit and never push**. This skill fixes and replies; committing and pushing belong to whoever called it. That boundary erodes silently, so treat any urge to "just commit it so the thread can be resolved" as the bug it is.
3. **NEVER resolve threads — except under `--autonomous`, and never on a Reject.** Interactively, thread resolution is the user's action in the GitHub UI after they've posted their reply or pushed changes, and this skill never performs it. Under `--autonomous`, Step 7c resolves a thread once the fix is in place and the reply is posted — the **Apply** and **Modify** outcomes only. A **Reject** stays open, always: nothing changed in the code, and the human reviewer has to see the disagreement and decide whether it stands. An escalated thread stays open too.
4. **Be honest in your assessment.** If the reviewer is right, say so. If they're wrong, explain why clearly. Don't just side with the PR author.
5. **Consider codebase context.** When evaluating suggestions, look at how similar patterns are handled elsewhere in the codebase using `Grep` and `Read`. Consistency matters.
6. **Keep replies concise.** Drafted replies should be 2-5 sentences. Long replies in code review threads are rarely read.
7. **Use the local codebase.** The user is expected to have the PR branch checked out locally. Use `Read`, `Grep`, and `Glob` to explore the actual code — don't rely solely on the diff from the API.
8. **No comments in the code.** When you apply a change, add no explanatory comment, docstring, or note recording what the reviewer asked for — a reviewer reading the next diff does not need the last review narrated back at them. That belongs in the drafted reply. Machine-read directives (linter suppressions, build pragmas, a doc-comment CI requires) are program input, not commentary, and stay allowed.
9. **Nothing this skill posts says where the feedback came from.** Not in a finding body, not in a drafted reply, not in a resolution note: no robot glyph, no skill name, no "automated review", no "AI", no "swarm", and no agent referring to itself. A finding on a pull request is a review note from the account that posted it, and that account is who is accountable for it to whoever reads the thread — a body that hands the point off to a tool invites the reader to discount it and tells them nothing they can act on. The single exception is 3b.4's `<!-- review-note:<dimension> -->` marker, which exists because 3b.2 and 3b.5 have to find the comment again on a later run and which no reader ever sees. **The chat side is not covered**: Step 4 still tags an item `— review-code: correctness` in the terminal, where provenance is the user's own record of their own run.
10. **A body goes to the script on stdin. A heredoc and a redirect from a file are equally correct, and an argument never is.** The script reads stdin either way and neither form lets the shell touch the text, so there is nothing to choose between them on safety. What there is to choose between them on is the worktree isolation guard, and that is why both have to stay available: **the guard reads the text of the whole command, heredoc body included**, and refuses one that feeds a script outside the worktree any text naming `git` — even though nothing in that text executes. A review of a repository whose subject is `git` is almost entirely comments about `git`, so on those repositories the heredoc is refused for most findings and most replies. A redirect keeps the prose out of the command and is accepted. This rule used to ban temp files outright and mandate the heredoc, which left a worktree-isolated autonomous run with no sanctioned way to post at all; one did it with a redirect five times in direct violation of the file it was following, and was right to. The ban it replaced had the correct reason attached to the wrong form.
