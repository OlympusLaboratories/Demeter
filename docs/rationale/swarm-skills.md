# Swarm skills: history and measurements

Moved verbatim out of `profiles/<profile>/.claude/skills/{docs-humanize,review-kludge,review-code,changes-description,changes-diagram,workflow-resume}/SKILL.md`. Each section names the skill and the heading whose rule it explains, and holds the paragraphs as they read before they were cut or tightened. The inline scripts of `docs-humanize` and `review-kludge` are not here: they moved unchanged to each skill's `workflow.js`. Where a paragraph here disagrees with the skill, the skill is right: some were cut because they were wrong. Read the section before you change that rule.

## docs-humanize: Humanize — Make an AI-Written Doc Readable by a Human

Take a document that was generated rather than written — a Notion page, a markdown file, a Linear ticket, or a set of them — and turn it into something a person reads once and acts on. Five readers with incompatible demands fight over it: an archivist who will not let a real fact disappear or a fake one appear, a skimmer who wants two thirds of it gone, a newcomer who cannot define half the nouns, a hawk who can smell generated prose at a glance, and a doer who has to start work on Monday from whatever survives. A structural editor referees and owns the shape; a composing editor writes against it; an auditor proves every load-bearing fact made it through and nothing was invented on the way.

The sibling skill `changes-description` debates a merge request description against a diff. This one has no diff. The source text is simultaneously the ground truth and the thing on trial, so the swarm's first act is to build a **fact ledger** — a numbered inventory of everything load-bearing in the source — and everything downstream is measured against it. Without that ledger, "nothing was lost" is a feeling. With it, the auditor reports *ledger item 14 is gone* and the run either restores it or says so out loud.

## docs-humanize: Who reads this

Write for someone who **did not write this document, was not in the meeting, and has about ninety seconds before they decide whether to keep reading.** They are not stupid — they are uninformed and busy. They should finish knowing what this document is for, what is actually true, what is still unknown, and what they are supposed to do next.

That reader is why this is a fight rather than a cleanup pass. The four things they need — that it is faithful, that it is short, that it is comprehensible, and that a human thought about it — trade against each other, and a single rewriting pass quietly sells three of them to buy the fourth. The most common sale is faithfulness: a model asked to "make this readable" produces something beautiful and subtly different, and the difference is undetectable because the original is now gone.

Two failure modes matter more here than in any sibling skill:

- **Invention.** A rewrite that adds a plausible rationale, a round number, a confident claim where the source hedged, or a next step nobody agreed to, is worse than the wall of text it replaced. The wall was merely unreadable. The rewrite is wrong and readable, which means it gets believed and forwarded.
- **False certainty.** Generated documents assert. Real documents have holes. If the source does not say who owns something, the output does not guess — it says nobody is named. A document that admits three unknowns is more useful than one that smooths them over, and the swarm is instructed to treat a missing Unknowns section as a defect whenever the ledger recorded an open question.

## docs-humanize: 1a. Fetch the source

> **Never launch with a stand-in `source`.** The script rejects an empty string and a few obvious placeholder shapes, but `"source": "the doc content goes here"` will sail through and burn a 23-agent run rewriting that sentence. Paste the real text into `args` first, before you write any of the digest around it.

## docs-humanize: Step 2: Run the Swarm

Call the **Workflow** tool with the script below, passing `args` as a **real JSON object, never a JSON-encoded string**:

**`repoRoot` is the absolute path of the checkout these agents stand in, and it is what lets their write prohibition name a tree rather than gesture at one.** Read it in a call of its own and write the literal into `args`:

Three things about that one line. It **prints** rather than capturing into a shell variable, which is the shape the worktree isolation guard refuses. `--show-toplevel` is right here where `--git-common-dir` is this repo's rule elsewhere — that rule is about labelling a *session's* repository, and what these agents read is the worktree they are standing in. And the command fails outside a repository, which is an ordinary outcome here rather than an error: the target is as often a Notion page or a ticket as a file, so **omit the key** when it fails. The prohibition still arrives, naming the tree in words instead of by path, and it still binds — an agent given no root may write nowhere rather than anywhere.

**Always pass the script inline via `script`.** Never re-run this skill's workflow with `scriptPath` or `resumeFromRunId` — those replay a frozen snapshot from the run they were taken in, silently discarding any fix made to this file since. The one sanctioned exception is `/workflow-resume`, which pairs `resumeFromRunId` with the script re-read from **this** file.

## docs-humanize: Step 2b: Surface the Run ID for `wfwatch`

The **Workflow** tool runs the swarm in the background and its tool result includes a **run ID** (`wf_…`). The user has a shell function, **`wfwatch`**, that live-tails a run by that ID.

**In the same turn that launches the workflow — before you yield — print the run ID with the exact command:**

Use the **actual** `runId` from the Workflow tool result verbatim.

**Then end your turn — never block the session on the swarm.** The run continues in the background and a task notification re-invokes you when it finishes. No `TaskOutput` on the workflow's task, no `Monitor`, no `ScheduleWakeup`, no polling the journal, no sleep, no filler tool calls. None of it makes the result arrive sooner and all of it costs the user their session. If they send other prompts meanwhile, answer them normally. The completion notification is the only thing that resumes this skill; when it arrives, continue with Step 3.

## docs-humanize: Step 3: Present the Result

- **`audited` false** → print `fidelity audit did not complete — this rewrite is unverified against the source` on its own line and report no counts. This is the one result that should stop a write-back: say plainly that you would not paste it anywhere yet.
- **`invented` non-empty** → say how many claims traced to nothing and were cut. This is the most useful number in the run, and a repeat offender means the purpose digest was thin.
- **`missing` non-empty** → name the facts the rewrite lost and the auditor restored.
- **`unanimous` false** → say so and list `outstanding`.
- **`repaired` true** → note that the last round's objections were applied but never re-judged.
- **`judgesReported` under 5** → print `N of 5 judges reported` and never print "unanimous".
- **`breaches` non-empty** → print them verbatim. The document is outside its measured limits and the honest move is to offer another pass or to say the source may be two documents. When `unanimous` is false and `outstanding` is empty, the breaches are the reason — say so, rather than printing a non-unanimous verdict with nothing behind it.
- **`observations` non-empty** → print them as observations, never as defects. Nothing in that list is a thing to fix: the usual entry is a document that came in under the band floor, which on a padded source is the skill working. It is there so a human can glance at the ledger, and the one response it must never produce is adding words.
- **`shapeRefereed` false** → say plainly that the structural editor died and the document was built on one persona's outline with no tie-breaks applied. That is the result most worth re-running, because a lopsided shape is invisible in a well-written document.
- **`openQuestions` non-empty** → list them under the record even though they are in the document. They are what the reader most needs to see, and they are what a generated source most reliably hides.
- **`ratio` below the band floor** → it arrives in `observations`; see above. Never offer to lengthen the document to reach the floor.

## docs-humanize: Important Rules

1. **The packet is the run.** Subagents see only `args`. A thin `purpose` digest produces a fluent rewrite of the wrong document, and it will read well — which is what makes it dangerous.
2. **Never invent.** If the source does not say why, the rewrite does not say why. "No owner is named" is a finished sentence.
3. **Uncertainty is content.** The open questions are the most valuable thing in most generated documents, because they are what the generator smoothed over. They survive every pass.
4. **The original is sacred until the user says otherwise.** Save it before any write, offer suggested edits over overwrites on anything the user does not own, and never rename a ticket.
5. **Format is not up for debate.** The house rules bind every persona, including the thorough one who wants a background section.
6. **Match the tool to the document.** A four-line ticket does not need a 23-agent swarm. For something trivial, say so and offer to tighten it directly, or run `--quick`.
7. **Report honestly.** A non-unanimous result, a failed audit, or a residual breach is a real signal about the document — usually that it is two documents — not a formatting problem to smooth over.
8. **The limits are arithmetic, not taste.** They are measured in code and handed to the agents precisely because "make it concise" is satisfied by six 40-word sentences.
9. **Shape is settled before prose.** The panel decides what the document is and what order it goes in; the composing editor decides how it reads and may not change what it claims. An editor allowed to do both trades facts for flow and calls it tightening.
10. **A human voice outranks polish.** Where someone actually wrote something, this skill edits. It only writes free-hand over prose that a machine produced.

## review-kludge: Ultra-Kludge — Refactor Opportunity Swarm

> **Preflight — confirm the Workflow tool exists.** Before Step 3, verify the `Workflow` tool is actually provisioned (`ToolSearch` with `select:Workflow`). It is **not** available in every session. If it's missing, do **not** abort and do **not** claim the run can't happen — run the identical three-phase pipeline with the **Agent** tool instead, per **Step 3c** below. (`wfwatch` is just a user shell function that tails a journal file; its presence says nothing about whether the `Workflow` tool is provisioned — the two are unrelated.)

## review-kludge: Step 1: Determine the Review Scope

> **This step needs no default branch, and the block that used to compute one here is gone.** It set
> `DEFAULT_BRANCH` from `git symbolic-ref` with a `git branch -r` fallback, and nothing in this skill ever
> read the value — this skill reviews the code as it stands and diffs against nothing, so every scope below
> is a window over history or a set of paths rather than a comparison with a branch. Measured from inside a
> `.claude/worktrees/` worktree, which is where a hand-invoked `/review-kludge` stands mid-fix-run on a
> `--branch new` run: the three-statement block was **refused** as *names git in a form too complex to
> verify that it stays inside the worktree*, while each of its two probes runs on its own and both fences
> below run as written. So it was deleted rather than split — splitting is what `review-code` Step 0 needed,
> because that skill diffs against the default branch and genuinely needs the value. Do not reinstate it,
> and do not read this as a reason to split the fences below.

## review-kludge: Step 3: Run the Refactor Swarm

Call the **Workflow** tool with the script below, passing `args` as a JSON object:

Three things about that one line. It **prints** rather than capturing into a shell variable, which is the shape the worktree isolation guard refuses. It sits in **this** step rather than in Step 1, whose fences `tests/check-review-kludge-git-shape.py` holds to resolving no git value at all. And `--show-toplevel` is right here where `--git-common-dir` is this repo's rule elsewhere — that rule is about labelling a *session's* repository, and what these agents read is the worktree they are standing in. Omitting the key is not fatal: the prohibition still arrives, naming the checkout in words instead of by path. Pass it anyway.

Use this script verbatim. The one barrier (pattern synthesis) is deliberate — distilling the emergent architecture and merging cross-cutting duplicates genuinely needs every area's findings at once.

**The critique panel is batched, not per-proposal.** Each skeptic votes on every consolidated proposal, so a run costs `areas + 1 + VOTES` agents rather than `areas + 1 + proposals × VOTES`. The saving is not the main reason. A skeptic holding the whole list is the only one that can see that two proposals contradict each other, collide in the same file, or are the same refactor described twice — a skeptic handed one proposal in isolation cannot, however many of them there are. Each gets a distinct emphasis, because identical prompts over an identical list produce one opinion counted several times.

`review-code`'s per-finding panel is the deliberate exception rather than an inconsistency to tidy up: a point defect at one `file:line` is confirmed by tracing a single code path, so isolating each skeptic there is what stops cross-contamination between unrelated findings. A refactor proposal is the opposite — it is only judgeable against the whole set.

**Always pass the script inline via `script`** — never the `scriptPath` a previous run snapshotted, which replays whatever version of this pipeline was current then. To rescue a run killed by a spend limit, use `/workflow-resume`: it pairs `resumeFromRunId` with the script re-read from this file.

## review-kludge: Step 3b: Surface the Run ID for `wfwatch`

The **Workflow** tool runs the swarm in the background and its tool result includes a **run ID** (of the form `wf_…`). The user has a shell function, **`wfwatch`** (defined in their `.zshrc` / `.bashrc`), that live-tails a workflow's progress by that ID.

**In the same turn that launches the workflow — before you yield — print the run ID to the user in a copyable form, with the exact command to watch it.** For example:

Use the **actual** `runId` string from the Workflow tool result verbatim (do not fabricate or abbreviate it — `wfwatch` resolves the run's journal by exact ID).

**Say that the Patterns phase is one long turn with no intermediate output**, because otherwise a working synthesis is indistinguishable from a hang and the only way to find out is to poll `journal.jsonl` by hand. The script logs the observation count as it enters the phase, so the journal carries one event between `started Patterns` and the next phase — but a single `agent()` call cannot report progress from inside, so there is nothing further to emit until it returns. Minutes of silence there is the expected shape, not a stall.

**Then end your turn — never block the session on the swarm.** The `Workflow` tool has already returned: the run continues in the background and a task notification re-invokes you when it finishes. So print the block above, say the sweep is running, and yield, which leaves the user free to keep submitting prompts for the whole run. Do not hold the turn open to wait for it — no `TaskOutput` on the workflow's task, no `Monitor`, no `ScheduleWakeup`, no reading the journal or running `wfwatch` yourself on a loop, no sleep, and no filler tool calls to pass the time. None of that makes the result arrive sooner, and all of it costs the user their session for the length of a full swarm. If they send other prompts meanwhile, answer them normally and stay responsive. The completion notification is the **only** thing that resumes this skill; when it arrives, continue with Step 4.

## review-kludge: Step 3c: Fallback when the Workflow tool isn't available

If the preflight found no `Workflow` tool, run the **same** Analyze → Patterns → Critique pipeline manually with the **Agent** tool. This is a supported path, not a degraded guess: the three phases, the agent counts and the batched critique panel are the same ones the script runs, so what it loses is the harness's structured schema-enforcement and true live-streaming and nothing else. Do **not** ask permission first: the user already opted in by invoking the skill.

**Phase 1 — Analyze (parallel):** launch one background `Agent` per feature area (subagent_type `general-purpose`, `model: "sonnet"`). Give each the Step-3 analysis prompt for its area (the `LENSES`, the "prefer a pattern already in THIS codebase", the "don't pad / return empty if clean" rules) and ask it to return a JSON array of proposal objects with the `PROPOSAL_ITEM` fields plus concrete `file:line` locations. Collect each result on its completion notification.

**Phase 3 — Critique (parallel):** launch **`VOTES` skeptic agents** (5 for scale 3, else 3) with `model: "sonnet"` — the same panel the script runs. Each reads the whole consolidated file and votes keep/drop **on every proposal**, returning a JSON array of `{id, keep, reason}`. Give them the Step-3 skeptic prompt (default keep=false; kill over-engineering/premature-abstraction/behavior-changing/churn; verify claims against real code with Read/Grep — the proposals were written by other agents and may be wrong), including the contradiction check: a proposal dropped because another one conflicts with it, collides in the same file, or duplicates it must name that other id. Give each skeptic one of the script's five emphases (dead-code grep rigor, effort-vs-payoff, layering/correctness, whole-codebase convention, behavior preservation) so they aren't redundant. Tally each proposal over the ballots that actually name it: **majority keeps**. Count the proposals that drew fewer votes than there were skeptics and report that in Step 4 — a batched skeptic can skip a proposal, and a proposal dropped for want of a vote must not read as one the panel rejected. Rank survivors by impact → risk → effort, exactly as the script does.

## review-kludge: Step 4: Present the Refactor Report

**If `underVoted` came back above zero, name it in that line.** Those proposals were dropped because part of the panel never voted on them, which is a skeptic running out of attention rather than a verdict on the proposal — and it is the one way this pipeline can report a thin result that looks like a clean codebase.

**If `synthesisFailed` came back true, lead with it and never present the run as clean.** Say plainly, before the proposals: the consolidation produced nothing, so the proposals below are the **raw, un-merged, un-deduplicated** list, in which the same refactor may appear several times under different ids. A degraded run is a partial result to re-run, and the one thing it must never look like is a verdict on the codebase. Recommend re-running, at a narrower scope or a lower `scale` if the area count was large.

**Read `patterns` before saying anything about the emergent architecture, because the flag does not cover it.** `synthesisFailed` reports only that the consolidated list came back empty, and the stage emits `patterns` *first* — so a truncated answer routinely carries real patterns beside a failed consolidation. An empty `patterns` means the emergent-architecture section is missing because the stage produced none, which is not the same as the code having no patterns; a non-empty one means present them exactly as a healthy run would and say the consolidation alone failed. The `log()` line already reports the count for this reason, and a report claiming no patterns over a run that returned eight has thrown away the headline deliverable it was trying to protect.

**If `unmaterialized` came back above zero, name it.** Those are consolidated entries the synthesizer emitted without a title, a problem or a refactor, so there was nothing to build a proposal from. An entry carrying `ref_ids` is recovered by the orphan backfill, but a referenceless one is lost outright — so a non-zero count on a run with few orphans means the synthesizer was emitting half-formed cross-cutting proposals, and the ones it lost are not in the list below.

**If `orphans` came back above zero, name the count in the summary line.** Those are raw proposals the synthesizer did not reference, carried through as passthroughs rather than dropped. A handful is ordinary — the synthesizer lost track of a few ids — and over-inclusion is safe because the panel filters. A number close to `raw` means the synthesis barely consolidated anything, which is worth saying even though `synthesisFailed` is false.

## review-code: Step 0: Resolve What You Are Reviewing

**One command per call, and the default branch written into the next one as a literal.** This step
runs on every invocation, before the mode is known, and this skill is reached from inside a
worktree on every `--branch new` run — `autopilot` Step 5b, `fix-linear` Step 6f and
`fix-freeform` Step 5e each invoke it there, and that is this machine's default. The isolation
guard refuses the block this replaced with *names git in a form too complex to verify that it
stays inside the worktree*, and what it judges is the **whole command's static complexity** rather
than any one construct. Measured from inside a worktree, which is what settles the shape of the
fix: the original fence is refused, and so is a single assignment with one more statement after
it, while `DEFAULT_BRANCH=$(git symbolic-ref … | sed …)` **on its own runs** — so the substitution
is not the trigger and neither is the pipe. Do not read this as a reason to split every block that
names `git` — the `IS_BRANCH` block above runs as one call, variables, `if` and `&&` included.
What it may not absorb is the `git fetch`, which tips the same block over on size alone. Shell
state does not survive between calls either — only the working directory does — so once the block
is split the default branch cannot ride in a variable and has to be written in.

## review-code: Step 1: Gather the Proposed Changes

**The size trigger described here is gone from `review-code`.** [A review is whole, or it does not count](#a-review-is-whole-or-it-does-not-count) says why. The measurements still explain the collapse.

  **Measure the bytes rather than estimating them, because the line and file counts cannot see them.** `git --no-pager diff <merge base> -- . | wc -c` is the reading that matters: a Conventions bullet in a `CLAUDE.md` is a single line of several thousand characters, so a one-bullet edit is 1 changed line and tens of kilobytes. Measured on two of this repository's own documentation changes — **5 files, 213 lines, 37,352 bytes** and **9 files, 1171 lines, 176,453 bytes** — every one of those four counts sits an order of magnitude under both of the older triggers, while the second is roughly 44k tokens of diff in each prompt that carries it. **That is the whole fleet rather than the lenses alone**: `context` is interpolated into the skeptic prompts as well, so the count is the lenses plus `VOTES` skeptics on each verified location — 21 agents on the `scale: 1` run this was measured on, which is a fact about that run's cluster count rather than about the scale. This trigger is about the payload and never about the fleet — **Step 2's scale table is sized on the change itself and does not move because the payload shrank**, so do not reach for it here.

- **Several profile copies of one change: collapse the identical ones to a single copy, on every diff rather than only a big one.** A change to anything under `profiles/<profile>/.claude/` lands in three real profile copies, and `profiles/check-transform.py` *enforces* in CI that the two work copies are byte-identical and that the home copy is the transform of them. That enforcement is what makes the collapse lossless rather than a trade. Pass one copy of each repeated hunk plus a `[TRUNCATED: …]` note naming the count and the omitted paths, exactly as the huge-diff case above already does, so a reviewer can `Read` the copies that were left out.

  Three things decide whether it fires at all, each measured rather than assumed. **Hash the hunk content, never the whole per-file section** — every line above the first `@@` carries the path, so the `work_darwin` and `work_linux` sections of one edit differ in the `diff --git` line and in both the `--- a/<path>` and `+++ b/<path>` lines, and a byte-compare of the section matches nothing at all. **Take each section from its first `@@` to the end and hash that**, which excludes every header git emits — `diff --git`, `index `, `--- `, `+++ `, a mode change, a rename — rather than naming them in a list that goes stale the next time git adds one. Measured on this change's own diff: hashing the whole section minus `index `, `--- ` and `+++ ` gives 8 sections and 8 distinct hashes, so nothing collapses at all, while hashing from the first `@@` gives 4 and the two trios the prose predicts. **A section carrying no `@@` at all — a pure rename, a mode change — is never collapsed**, since its hunk content is empty and every such section would otherwise hash alike. **Only the work pair is guaranteed identical**, so hash all three and collapse whichever actually match rather than assuming a trio: the home copy matches only where the transform is the identity on that text, which it is for a bullet naming no forge vocabulary and is not otherwise. Measured both ways on the two diffs above — three identical `.claude/CLAUDE.md` hunks on one, and a home `skills/AGENTS.md` hunk that differs from its work pair on the other. And **collapse `diff` only, never `files`**: the workflow parses both its scope filter and its `reviewedFiles` out of the name-status list, so leaving that list whole is what keeps every changed copy in scope and `discarded` at zero.

  **It is worth less than it looks and is still worth taking**, which is why it is unconditional rather than gated on a size. Measured on the same two diffs, unique content is 89% and 77% of the payload, so the collapse saves 11% and 22% — on both of them the dominant cost was a *single* root `CLAUDE.md` hunk, 25KB and 34KB, which is one copy and duplicated nowhere. So the byte trigger above is where the money is, and this is the half that costs nothing and loses nothing.
- **Diff lives outside the session's working directory** (a worktree of another repo, a sibling checkout, any `REPO_ROOT` that isn't the cwd): run every Step 1 command with `cd <that path>` and pass that path as `repoRoot`. This case has burned a real run — see the containment rules in Step 3, which you must not skip. Subagents inherit the *session's* cwd, not yours, so a reviewer told only "the file is over there" will still `Grep` the cwd, latch onto whatever unrelated code matches the diff's vocabulary, and review that instead. Nothing about the output will look wrong: agents complete cleanly, findings are specific and well-argued, and the verification panel confirms them — against the wrong file.

## review-code: Step 1b: Incoming mode — fetch, check out, and diff their branch

That prints `<repo path>/.git`, and the repository name is the last segment of `<repo path>`. **`--path-format=absolute` is load-bearing rather than tidy**: measured, the bare `git rev-parse --git-common-dir` prints `.git` from a main checkout and an absolute path only from inside a linked worktree — so a step that omits it works in the one position it was tested from and derives an **empty** repository name everywhere else. Incoming mode is hand-invoked, and the main checkout is where a hand invocation usually starts.

> **The out-of-repo location is what makes this mode runnable from inside a worktree, and it is the
> whole of the mechanism.** This skill is reached from inside a worktree on every `--branch new`
> run, which is this machine's default, so the isolation guard reads every command here. What that
> guard refuses is a git call aimed at the **shared checkout**, and it says so: `git -C` into
> another worktree of the same repository answers *redirects git to the shared checkout via -C*,
> and a `cd` into one before a `git` call answers *changes directory to the shared checkout (…)
> before running git*. Both were measured from inside a worktree, and both are a **different**
> refusal from the *too complex to verify* one Step 0 is about — so splitting the calls alone
> would not have reached them. A worktree of the same repository that lives **outside** the
> repository directory is not the shared checkout, and `git worktree add --detach`, `git -C …
> fetch`, `git -C … checkout`, `git -C … diff` and `git worktree remove` were each measured
> running against one. The review worktree used to land at `<repo>/.claude/worktrees/review/<NAME>`,
> which put every command in this step on the refused side of exactly that line.

> **`cd` is accepted out of the repository and is still not the form to use.** Measured: a `cd`
> into an out-of-repo worktree before a `git` call runs, and the shell's working directory is then
> **reset** to the session's own worktree. So a `cd` of its own followed by four separate `git`
> calls runs all four against the wrong tree and reports nothing — strictly worse than the refusal
> it replaced, which at least said so. `git -C <REVIEW_WT>` is the form, on every call.

Moving the worktree out also retires an assumption this step used to make about **somebody else's
repository**: at `.claude/worktrees/` it needed that path to be gitignored in the repo being
reviewed, or an un-ignored worktree showed up in the author's `git status` as an embedded
repository and a stray `git add .` could commit it. Under `~/.claude` there is nothing to check,
and that is already where this setup keeps run state — outside the repository, keyed by repo and
branch.

## review-code: Step 3: Run the Review Swarm

The script lives in [`workflow.js`](workflow.js) beside this file and encodes the review → collapse → adversarial-verify pipeline. You never need to read it to run the skill, and the notes below are about its shape rather than instructions to reproduce it. **The barrier between the review stage and the verify stage is deliberate, and it is the one place in this skill where a barrier is right.** Every lens is a separate agent writing its own prose, so two lenses that find the identical defect at the identical line produce two different summaries, and a key over the summary text can only ever catch a byte-identical restatement — which independent agents do not produce. Collapsing candidates by `file:line` needs every lens's findings at once, and it has to happen *before* the skeptics are spawned, because that is where the spend is: `VOTES` agents per surviving candidate. Five lenses finding one defect used to buy fifteen verifiers proving the same thing, and five near-identical rows for you to collapse by hand. The barrier costs the gap between the fastest and the slowest lens, once — wall clock is the slowest review plus the slowest verify rather than the slowest single chain, and that gap is worth a fifth of the agents. Do not restructure it back into a `pipeline` over the dimensions. **One panel is not one verdict**: a location can hold two unrelated defects, so each skeptic returns a verdict per *claim* and the entry is headlined by the highest-severity claim the panel actually upheld — pooling them into a single boolean reported a refuted critical finding as confirmed.

**Pass the script by `scriptPath`, pointed at `workflow.js` beside this file. Never point `scriptPath` at a Workflow snapshot, and never pass `resumeFromRunId`.** The distinction is a directory, and it is the whole rule:

A snapshot is what a call that passed `script` inline leaves behind, and it is frozen at the moment it was taken. Replaying it silently runs whatever version of this pipeline was current *then*, discarding any correction made since, while the run looks entirely normal. That has already happened once: a fixed skill bypassed by a `scriptPath` pointing at the pre-fix snapshot from the very run it was fixing.

`workflow.js` is the opposite of that, and the difference is not a matter of care. It is the only copy of the script, it is the one under version control, and the tool **re-reads it on every invocation** — editing the file and re-invoking the same path is the documented way to iterate on a workflow. So the failure the old ban existed to prevent is prevented *by construction*: there is no pre-fix copy to replay, because there is no copy. A `scriptPath` invocation also writes no snapshot of its own, so it cannot manufacture the thing being banned.

**The diff still has to be re-sent on every launch, and that cost is real and unavoidable.** `args` must be inlined into the prompt: the Workflow tool has no file-based form for it, and workflow scripts have **no filesystem access at all**, so there is no way to hand the swarm a path to read the diff from. Measured on a real run, a 16KB diff is about 4k tokens per launch. Carrying the diff behind a path and letting each agent read it would remove that, and it is **deliberately not done** — the resume cache is content-addressed over each agent's whole prompt, which is exactly what makes a branch that moved while paused void the cache instead of replaying findings about code that no longer exists. Behind a path the cache would stop noticing.

So a re-run pays for its `args` and nothing else, and `/workflow-resume` is the route: it pairs `resumeFromRunId` with this skill's live `workflow.js` and recovers the original `args` from disk with `workflow-runs.py args <run_id>`. Resuming any other way is the bug above.

## review-code: Step 3b: Surface the Run ID for `wfwatch`

The **Workflow** tool runs the swarm in the background and its tool result includes a **run ID** (of the form `wf_…`). The user has a shell function, **`wfwatch`** (defined in their `.zshrc` / `.bashrc`), that live-tails a workflow's progress by that ID.

**In the same turn that launches the workflow — before you yield — print the run ID to the user in a copyable form, with the exact command to watch it.** For example:

Use the **actual** `runId` string from the Workflow tool result verbatim (do not fabricate or abbreviate it — `wfwatch` resolves the run's journal by exact ID).

**Then end your turn — never block the session on the swarm.** The `Workflow` tool has already returned: the run continues in the background and a task notification re-invokes you when it finishes. So print the block above, say the review is running, and yield, which leaves the user free to keep submitting prompts for the whole run. Do not hold the turn open to wait for it — no `TaskOutput` on the workflow's task, no `Monitor`, no `ScheduleWakeup`, no reading the journal or running `wfwatch` yourself on a loop, no sleep, and no filler tool calls to pass the time. None of that makes the result arrive sooner, and all of it costs the user their session for the length of a full swarm. If they send other prompts meanwhile, answer them normally and stay responsive. The completion notification is the **only** thing that resumes this skill; when it arrives, continue with Step 4.

## review-code: Step 4: Present the Report

**Read the confirmed findings against EACH OTHER before presenting them.** The collapse handles only the easy case — the same defect at the same line — and each surviving location is still verified in isolation by its own panel, so nothing in the pipeline notices when two of them cannot both be true — one asserts a config value is ignored entirely, another asserts that same value changes behavior elsewhere, and both come back confirmed 3/3. Scan for pairs whose mechanisms are mutually exclusive, or where one finding's premise is the negation of another's. When you find such a pair, do not report both as fact: say which one the code actually supports (verify the load-bearing mechanism yourself — read the library source, run the command), and say plainly that the other's mechanism is wrong. Findings that are merely facets of one underlying defect should be grouped under it rather than listed as separate discoveries, and where finding B is a straightforward consequence of finding A, say so instead of counting it as independent evidence.

**In an infrastructure-as-code repo, never let a finding treat `origin/main` as the deployed state.** Terraform/Helm/kustomize reviewers reason "state today holds X, this diff re-keys it, therefore apply destroys X" — and they derive "state today" from the default branch, because that is all they can read. But applied state is whatever was last *applied*, which in an Atlantis-style apply-before-merge shop routinely includes unmerged branches. A diff that merely re-synchronises the repo with already-applied state then looks exactly like a destructive migration, and every skeptic confirms it, because git genuinely says what they claim.

The tell is a cluster of findings on one resource whose argument is about `for_each` keys, resource renames, or `moved` blocks. Before reporting any of them, check whether the change is already live:

Then confirm against the provider, not the repo — `gcloud ... list`, `terraform state list`, or the Atlantis plan on the MR. If you cannot reach the provider (expired credentials, no MR yet), say the premise is **unverified** and name the one artifact that settles it. Do not present the cluster as confirmed defects, and do not silently drop it either; a destroy that is real and a destroy that is already applied read identically in the diff.

**When findings agree on a premise that lives in ANOTHER repo, check that repo is current before believing any of them.** The scope filter only proves reviewers named a file from the diff; it says nothing about where they got their *semantics*. A config-only repo (Terraform, Helm, kustomize) rarely contains the engine that consumes it, so reviewers go read the sibling checkout — and a sibling checked out behind `origin/main` is a real, relevant, authoritative-looking file that is simply out of date. Every skeptic then confirms, because the stale code genuinely says what they claim.

The tell is unanimity on a mechanism the diff itself does not contain: several lenses independently "confirming" the same external behavior, often quoting the same function. When you see it, before writing a single finding into the report:

A non-zero exit means the reviewers read pre-fix code and the findings are void. Then **prove the current behavior by executing it** — find the test covering the claimed exploit and run it against `origin/main` in a throwaway worktree. A passing test named after the exact scenario settles it in a way that another file read never can, because reading is what produced the error. Report the run output, not your reasoning about it.

**This is a hard stop, and "I verified the finding by editing" is the way it gets broken.**
Reproducing a finding is legitimate and encouraged — mutate a file, run the test, restore
it. What is not legitimate is letting the *fix* follow in the same turn because the
diagnosis is fresh and the edit is small. The user asked for a review. A review that
silently rewrites the code it reviewed has taken a decision that was theirs, and it takes
it at the worst possible moment: after they have read the report and before they have
answered it.

Concretely, in this step you may not call Edit or Write on any file in the diff, however
obvious the fix. Not the one-line test assertion. Not the doc sentence the review found
wrong. Not "while I was in there". The fixes go in Step 6 as an *offer*, and the user
picks.

**Check the branch state before reporting, and put it in the report.** Run
`git log --oneline -1`, `git status --porcelain`, and `git ls-remote --heads origin <branch>`.
Work you reviewed from the working tree may have been committed and pushed between the
launch and the notification — the swarm takes minutes and the user is not idle. When the
branch is pushed, say so in the report and frame every offered fix as a follow-up commit
on an open MR, never as an edit to pending work. An unrequested edit on top of a pushed
branch is worse than one on a dirty tree: it desynchronises the user's local checkout from
the MR other people are already reading, and they find out from `git status`, not from you.

## review-code: Important Rules

1. **Never fabricate or pad findings.** Report only what the workflow confirmed. An empty result is a valid, good outcome.
2. **Scale to the change.** Don't summon `scale: 3` for a typo fix. Follow the table in Step 2.
3. **Review only, by default.** Do not modify code, commit, push, or touch external state. The only sanctioned edit is one the user asks for *after* reading the report, in reply to the Step 6 offer — never in the turn that presents the findings, and never inferred from their having run the review at all. Running `/review-code` is a request to be told what is wrong, not permission to change it.
4. **Findings must be diff-scoped.** Pre-existing issues outside the proposed changes are out of scope unless the diff newly exposes them.
5. **Verification is adversarial on purpose.** The skeptic panel defaults to "refuted"; that's what keeps the signal high. Don't loosen it.
6. **Report honestly.** If the diff was truncated, a lens errored, or coverage was capped, say so.
7. **Check `reviewedFiles` against the diff's own file list before reporting anything** — the count, not just the paths. A file git listed that is missing from `reviewedFiles` was excluded from the scope filter, so a finding about it would have been thrown away as a stray and the run would still report `discarded: 0`. Say which files were excluded, and read them yourself rather than letting the summary imply they were covered. **Also check that every finding names a file from the diff.** Both known failures of this skill produced complete, confident, adversarially-verified reports about files that were not in the diff. Cross-check `reviewedFiles` against the paths in `confirmed`; if they don't match, the run is void regardless of how good the findings look. Note that `discarded: 0` proves nothing on its own — it was 0 in a run where 100% of findings were out of scope, because the scope filter itself was disabled by the undefined-args bug.
8. **Match the tool to the diff.** A one-file, few-dozen-line change does not need 27 agents. If the swarm's setup cost exceeds the change, say so and offer to read it yourself instead.
9. **Incoming branches are read-only.** Never commit, amend, push, rebase, or force anything on somebody else's branch, and never check it out over the user's working tree — it gets a detached worktree or it does not get reviewed.
10. **Never post a comment.** The pack is printed in chat for the user to paste, edit, and prune. Posting to the MR is their action, not yours, and it stays that way even if a tool is available that could do it.
11. **Never remove the review worktree unless asked.** Offer it in Step 6 and leave it alone otherwise — cleanup is the user's call, and a re-review after the author pushes wants that worktree still there.
12. **Say which mode ran.** Every report and every pack opens by naming the branch and base it reviewed. A review of the wrong branch reads exactly like a review of the right one.

## changes-description: What `--one-shot` keeps, and why it keeps exactly that

`--one-shot` is not "the same skill with fewer agents". It removes the four-persona contest — the drafts, the cross-examination, and the judging rounds — and keeps the two phases that are **arithmetic rather than opinion**:

- **The budget.** `measure()` counts words and bullets in code. This is deliberate: the one time a writer here was trusted to respect a stated limit it produced 913 words while satisfying every rule it had been given, because "3 summary sentences" says nothing about sentence length. A one-shot description of a large diff is still a 320-word description.
- **The fact-check.** It reads the diff and the checkout and proves the claims are true. A single unopposed writer needs this *more* than a panel does, not less — nobody else read the text.

What you genuinely lose is the adversarial pressure: the skimmer forcing cuts, the novice forcing plain language, the hawk hunting generated prose. The sole writer is handed the veto table and told to apply all four, which is weaker than four reviewers who each actually hold one. So use `--one-shot` for routine work where the diff is small and the stakes are low, and let the panel run when the description is the thing a reviewer will lean on.

## changes-description: What `--inline` is for, and what it still owes you

`--inline` is the setting for the run where the description is not the deliverable. The user wants the change request **open**, and a workflow of any size sits between the finished code and that open change request: even `--one-shot` returns a run ID and ends the turn, so the description — and the push, and the change request, and everything a caller does after them — arrives one completion notification later. `--inline` writes it in the turn it was asked for and the caller carries straight on.

What it gives up is every agent but you: no four-persona contest, no cross-examination, and **no independent fact-checker**.

What it still owes the reader is the part that is arithmetic rather than opinion, and it owes it *more* than a panel does, not less:

- **The template and the house rules.** The sections, their order, and the hard rules in the `HOUSE` block in [`workflow.js`](workflow.js) bind a hand-written description exactly as they bind a persona. The banned design-decisions section is the one that comes back when nobody is refereeing.
- **The budget, measured rather than estimated.** The one time a writer here was trusted to respect a stated limit it produced 913 words while satisfying every rule it had been given. You are that writer on this path. Count the words with the command in Step 2-INLINE; do not eyeball them.
- **A fact-check against the diff.** Nobody else is going to read this text before a reviewer does, so you read it against the hunks yourself, claim by claim.

Reach for it when the diff is small, or when the change request being open is worth more than the description being argued over. Let the panel run when the description is the thing a reviewer will lean on to read the diff.

## changes-description: Who reads this

Write for a real human reviewer who **did not write this code, does not have full context on the initiative it's part of, and gets overwhelmed by a jargon-y wall of text.** They may not fully understand the architecture being modified. They should be able to read the description top to bottom, once, and come away able to state what the MR does and why — without opening a design doc, a ticket, or a sibling MR.

That reader is the whole point, and they are the reason this skill is a fight rather than a single pass: the four things that reader needs — that it's accurate, that it's short, that it's comprehensible, and that a human actually thought about it — pull against each other, and a single writer quietly trades away three of them without noticing. The personas exist to make each trade explicit and contested.

What that reader needs above all is a **story, not an inventory**. A list of true facts about a diff, each individually defensible, leaves them knowing ten things and understanding none — they cannot tell which three matter or why these files changed together. So the description is built on a through-line: one sentence naming what this MR is about, chosen before any prose is written, with every part of the text earning its place against it. Selecting for that spine is the synthesis editor's job, rendering it is the composing editor's, and the novice persona holds the veto when the result still doesn't hang together.

## changes-description: 1a. Gather the diff

Still nothing and the default branch is `main`. The base is the skill's own argument with `--rounds N` / `--quick` stripped out, or the default branch when that is empty:

**One command per call, because the worktree isolation guard refuses a block it cannot statically unroll.** The single-line equivalent of the same work is accepted, so the refusal is about the shape rather than the content, and the block this replaced was nine coupled statements. Naming `git` is not what triggers it — Step 2-INLINE's counter names no `git` and is refused on size alone — so checking your own command for the word and finding none settles nothing. Shell state does not survive between calls either — only the working directory does — so the merge base cannot be carried in a variable and has to be written into each later command as a literal. That was already true of the block this replaced: it set `MERGE_BASE` here and Step 2-INLINE read it two steps later from a shell that had never seen it.

  **Measure the bytes rather than estimating them, because the line count cannot see them.** `git --no-pager diff <merge base> -- . | wc -c` is the reading that matters: a Conventions bullet in a `CLAUDE.md` is a single line of several thousand characters, so a one-bullet edit is 1 changed line and tens of kilobytes. Measured on two of this repository's own documentation changes — **213 lines, 37,352 bytes** and **1171 lines, 176,453 bytes** — both far under the older line trigger, the second roughly 44k tokens of diff per prompt. `CONTEXT` is interpolated into **eight** prompt sites in [`workflow.js`](workflow.js), so that is the multiplier the payload is paying.

- **Several profile copies of one change: collapse the identical ones to a single copy, on every diff rather than only a big one.** A change to anything under `profiles/<profile>/.claude/` lands in three real profile copies, and `profiles/check-transform.py` *enforces* in CI that the two work copies are byte-identical and that the home copy is the transform of them. That enforcement is what makes the collapse lossless rather than a trade. Pass one copy of each repeated hunk plus a `[TRUNCATED: …]` note naming the count and the omitted paths, the same marker the blockquote above already prescribes, so a drafter can `Read` the copies that were left out.

  Three things decide whether it fires at all, each measured rather than assumed. **Hash the hunk content, never the whole per-file section** — every line above the first `@@` carries the path, so the `work_darwin` and `work_linux` sections of one edit differ in the `diff --git` line and in both the `--- a/<path>` and `+++ b/<path>` lines, and a byte-compare of the section matches nothing at all. **Take each section from its first `@@` to the end and hash that**, which excludes every header git emits — `diff --git`, `index `, `--- `, `+++ `, a mode change, a rename — rather than naming them in a list that goes stale the next time git adds one. Measured on this change's own diff: hashing the whole section minus `index `, `--- ` and `+++ ` gives 8 sections and 8 distinct hashes, so nothing collapses at all, while hashing from the first `@@` gives 4 and the two trios the prose predicts. **A section carrying no `@@` at all — a pure rename, a mode change — is never collapsed**, since its hunk content is empty and every such section would otherwise hash alike. **Only the work pair is guaranteed identical**, so hash all three and collapse whichever actually match rather than assuming a trio: the home copy matches only where the transform is the identity on that text, which it is for a bullet naming no forge vocabulary and is not otherwise. Measured both ways on the two diffs above — three identical `.claude/CLAUDE.md` hunks on one, and a home `skills/AGENTS.md` hunk that differs from its work pair on the other. And **collapse `diff` only, never `files`**: nothing here derives a scope filter from that list, which is exactly why it has to stay whole — it is the only complete inventory of what changed that the panel ever sees, and a description that silently omits a changed file is the failure this skill is most often caught in.

  **It is worth less than it looks and is still worth taking**, which is why it is unconditional rather than gated on a size. Measured on the same two diffs, unique content is 89% and 77% of the payload, so the collapse saves 11% and 22% — on both of them the dominant cost was a *single* root `CLAUDE.md` hunk, 25KB and 34KB, which is one copy and duplicated nowhere. So the byte trigger above is where the money is, and this is the half that costs nothing and loses nothing.

## changes-description: Step 2-INLINE: `--inline` — write it here, no workflow

**Separate commands, and the counter in a file, because this step runs inside a worktree on most invocations.** The isolation guard refuses a command whose body it cannot statically unroll, and **size is what tips it** — not the word `git`, and not any one syntax. Measured from inside a worktree: the two `git` one-liners above are accepted, a five-line heredoc feeding `python3` positional arguments is accepted, and the ~30-line counter in that same heredoc shape is refused with *too complex to verify that it stays inside the worktree*. So splitting the block into three commands fixed the two `git` calls and left the third — the only one that measures anything — refused, which is how a step whose own instruction is *do not estimate it* came to have no runnable way to measure. A file invoked as a plain command has no body to unroll, and needs no transcribing before it runs.

**Write that path with `~`, never `"$HOME"`.** Also measured: `python3 ~/.claude/scripts/…` is accepted and `python3 "$HOME/.claude/scripts/…"` is refused, because a computed program operand leaves the guard unable to say which operand is the program. Step 2's rule for `workflow.js` is the opposite and does not transfer — the **Workflow** tool needs the expanded literal because it does not expand `~`, whereas the shell does.

Shell state does not survive between calls either — only the working directory does — so the counts cannot be held in variables across the split and have to be written into the counter's arguments as digits. The `description.md` path is written out for the same reason.

## changes-description: Step 2: Run the Debate

**Pass the script by `scriptPath`, pointed at `workflow.js` beside this file. Never point `scriptPath` at a Workflow snapshot, and never pass `resumeFromRunId`.** The distinction is a directory, and it is the whole rule:

A snapshot is what a call that passed `script` inline leaves behind, and it is frozen at the moment it was taken. Replaying it silently runs whatever version of this pipeline was current *then*, discarding any correction made since, while the run looks entirely normal. That has already happened once: a fixed skill bypassed by a `scriptPath` pointing at the pre-fix snapshot from the very run it was fixing.

`workflow.js` is the opposite of that, and the difference is not a matter of care. It is the only copy of the script, it is the one under version control, and the tool **re-reads it on every invocation** — editing the file and re-invoking the same path is the documented way to iterate on a workflow. So the failure the old ban existed to prevent is prevented *by construction*: there is no pre-fix copy to replay, because there is no copy. A `scriptPath` invocation also writes no snapshot of its own, so it cannot manufacture the thing being banned.

**The diff still has to be re-sent on every launch, and that cost is real and unavoidable.** `args` must be inlined into the prompt: the Workflow tool has no file-based form for it, and workflow scripts have **no filesystem access at all**, so there is no way to hand the swarm a path to read the diff from. Measured on a real run, a 16KB diff is about 4k tokens per launch. Carrying the diff behind a path and letting each agent read it would remove that, and it is **deliberately not done** — the resume cache is content-addressed over each agent's whole prompt, which is exactly what makes a branch that moved while paused void the cache instead of replaying findings about code that no longer exists. Behind a path the cache would stop noticing.

So a re-run pays for its `args` and nothing else, and `/workflow-resume` is the route: it pairs `resumeFromRunId` with this skill's live `workflow.js` and recovers the original `args` from disk with `workflow-runs.py args <run_id>`. Resuming any other way is the bug above.

## changes-description: Step 2b: Surface the Run ID for `wfwatch`

**Skip this step under `--inline`** — no workflow was launched, so there is no run ID, nothing to watch, and nothing to wait for. Never print a `wf_` block for a run that did not happen.

The **Workflow** tool runs the debate in the background and its tool result includes a **run ID** (`wf_…`). The user has a shell function, **`wfwatch`** (defined in their `.zshrc` / `.bashrc`), that live-tails a workflow's progress by that ID — the debate is worth watching, since the round-by-round objections show exactly which persona forced which sentence.

**In the same turn that launches the workflow — before you yield — print the run ID in a copyable form with the exact command:**

Use the **actual** `runId` from the Workflow tool result verbatim — `wfwatch` resolves the journal by exact ID.

**Then end your turn — never block the session on the swarm.** The `Workflow` tool has already returned: the run continues in the background and a task notification re-invokes you when it finishes. So print the block above, say the debate is running, and yield, which leaves the user free to keep submitting prompts for the whole run. Do not hold the turn open to wait for it — no `TaskOutput` on the workflow's task, no `Monitor`, no `ScheduleWakeup`, no reading the journal or running `wfwatch` yourself on a loop, no sleep, and no filler tool calls to pass the time. None of that makes the result arrive sooner, and all of it costs the user their session for the length of a full swarm. If they send other prompts meanwhile, answer them normally and stay responsive. The completion notification is the **only** thing that resumes this skill; when it arrives, continue with Step 3.

## changes-description: Important Rules

1. **The packet is the run.** Subagents see only `args`. A thin `context` digest produces a fluent description of the wrong thing — and it will read well, which is what makes it dangerous.
2. **Never invent rationale.** If the conversation didn't say why, the description doesn't say why. The fact-checker exists because three rounds of polishing turn a hedge into a confident falsehood.
3. **Format is not up for debate.** The house rules bind every persona. A "thorough" description with a design-decisions section is a failed run, not a thorough one.
4. **Respect what was discussed.** Where the user explained their reasoning in the chat, that reasoning goes in the packet and wins over anything a persona invents.
5. **Match the tool to the change.** A one-line fix does not need a fifteen-agent debate. For a trivial diff, run `--one-shot` (4–6 agents) or `--quick` (15–16); where the description is not the deliverable and the change request wants opening now, run `--inline` and launch nothing. **Never write a description by hand *outside* this skill**: freehand loses the mechanical word count and the fact-check, which are the two things this skill has evidence a lone writer gets wrong. `--inline` is how a hand-written description keeps both — the prose is yours, the budget and the fact-check are still compulsory, and Step 2-INLINE is where they are spelled out.
6. **The description ships alone.** Everything outside the code block is for the user's eyes, never for pasting into the MR.
7. **Report the debate honestly.** A non-unanimous result is a real signal about the change, not a formatting problem to smooth over.
8. **The budget is arithmetic, not taste.** It is measured in code and handed to the agents precisely because "1–3 sentences" was satisfied by three 50-word sentences. If the text cannot fit, say so — do not quietly widen the limit.
9. **Ceilings, not targets.** The caps scale with the size of the diff for the opposite failure: a fixed cap of 7 bullets produced exactly 7 bullets for both a three-constant timeout fix and a new subsystem. If a run keeps landing on its ceiling, the tier is wrong; fix the tier rather than letting the number pick how much gets said.
10. **Content is settled before shape.** The debate decides which facts appear; the composing editor decides how they read and may not change what is claimed. Keep those two jobs apart — an editor allowed to do both will trade away facts for flow and call it tightening.

## changes-diagram: Step 1: Read the environment

Every forge- and publishing-specific fact comes from the machine, not from this file:

`CR` is whatever this machine calls a change request. `STORE` is one of `claude`,
`mnemosyne`, `auto` or `local`. Run `"$ENV" check` to see every value at once.

Use `$CR` whenever you have to name the change request in what you write back to the user. Elsewhere prefer **the change** or **the branch** — they read correctly everywhere and need no lookup.

## changes-diagram: Step 2: Pick the base and the title

Run from the repo root (`git rev-parse --show-toplevel`).

- **Base**: `git merge-base <default-branch> HEAD`, or the target branch of the change when you know it. The diff is base → working tree, so committed *and* uncommitted tracked changes are both included; untracked files are not.
- If `git diff --stat <base>` is empty, stop and tell the user there is nothing to draw — most often the wrong base, or a branch that is already merged. An already-merged branch has an answer rather than only a stop; it is below. Do not publish an empty page.
- **Title**: the title of the change if you know it, else the ticket id and subject from the branch name or the most recent commit (e.g. `ENG-412 split the dispatch loop`).

## changes-diagram: After the merge: the base is the merge commit's parent, and the working tree moves with it

Then run **Steps 3 through 6 from inside `<scratch>/diagram-<sha>`**, with `BASE=<sha>~1`. Only once the page is published, tear it down:

## changes-diagram: Step 3: Build the graph JSON

Write outputs to the session scratchpad, **one folder per branch**, so republishing the same branch reuses the same file path and updates the same page instead of creating a second one:

- `--py-root` — the directory Python module paths are relative to. Derived from the **changed files**: each changed `.py` file is walked up to its nearest `pyproject.toml`, the package root holding most of them wins (ties broken by path, so the answer is deterministic), and the root is then resolved inside it by looking for `src/` with packages in it, then `python/`, then the packages that `pyproject.toml` declares, falling back to the package root itself. When the diff contains no Python — or none of it sits under a manifest — that same layout scan runs against the repo root instead. Deriving it from the repo layout alone found the first package root on disk and stopped, which gave every package in a monorepo the wrong root and so `mode=files`.
- `--package` — a dotted prefix that limits which modules become nodes. Derived from the changed modules' common prefix; when they share none, no filter is applied at all. Pass `--package ''` to switch the filter off explicitly, or a wider prefix when the change reaches past it.

## changes-diagram: Step 6: Publish

Branch on `$STORE` from Step 1.

## changes-diagram: `mnemosyne` — publish with the shared script

It prints the URL on stdout. `--purpose diagram` is the whole of the configuration. The
script looks up `diagram_folder` itself and omits the folder flag when that key is empty
— **never pass `--folder` with a name of your own**, because publishing refuses a folder
that does not exist and the run loses its diagram to a guess. The conditional form this
replaced, `${FOLDER:+--folder "$FOLDER"}`, is not shell-portable: bash splits it into two
arguments and zsh keeps it as one, so it fused the flag onto its value. The purpose also
publishes the page **public**, which is what makes the link worth attaching: a private
artifact is a 404 to everyone without an admin session, so the merge request reader it was
drawn for would have got a login screen.

## changes-diagram: Step 7: Reply

Then the one line about reach, **in the chat reply and nowhere else**: **the page embeds the diff of every changed function (callgraph mode) or every changed file (files mode)**, so anyone who can open it can read that code. Say who that is, because it differs by store and has been got wrong in both directions:

- **The self-hosted store** publishes a `--purpose diagram` page **public**. Anyone with the link can read it, deliberately — that is what makes the link worth attaching at all.
- **The Artifact tool** keeps it private until it is shared from its Share menu. Say so before anyone shares the link rather than after.
- **A local file** reaches nobody, and there is nothing to say.

**None of it is ever written next to the link.** Wherever the link travels — a merge request description, a ticket comment, a notification — it is a label and a URL, `**Diagram:** <url>`, with nothing after it. A trailing clause is noise on the one artefact other people also read, it restates what the page says the moment it opens, and the version of it that travelled furthest was false as well as unwanted: it annotated public pages as private. The reach note exists for the person deciding whether to share the link, which is the user, in the chat, once.

## workflow-resume: Workflow Resume — Restart a Killed Swarm from Cache

A `Workflow`-based skill — `review-code`, `changes-description`, `review-kludge`, `docs-humanize` — launches 4 to 26 agents. When the run is cut off by a usage limit, a `TaskStop`, a crash or a closed session, **every agent that finished before the cut is still on disk.** This skill finds that run, says what it lost, and then either resumes it from cache or harvests what completed.

## workflow-resume: Step 4: Resume It

- `resumeFromRunId` set to the run id (the merged id, if Step 3 merged).
- `scriptPath` set to the owning skill's **live `workflow.js`**, beside its `SKILL.md` — `$HOME/.claude/skills/<skill>/workflow.js`, resolved absolute, since the tool does not expand `~`. **Two of the four skills above have no `workflow.js`:** `review-kludge` and `docs-humanize` still carry their script in a fenced block, so for those two pass `script` **inline, re-read from the owning skill's live `SKILL.md`**. Either way what goes over is the live script, which is the whole requirement — the path is only the cheaper way to send it where it exists.
- `args` from the original run when HEAD has not moved:
  ```bash
  python3 ~/.claude/scripts/workflow-runs.py args <run_id>
  ```

## workflow-resume: Important Rules

1. **Never re-run a swarm from scratch as a fallback.** If it cannot be resumed or harvested, say that and ask. A silent full-price re-run is the exact outcome this skill exists to prevent.
2. **Never resume through a frozen copy of the script.** Pass the owning skill's live `workflow.js` where it has one, and the script re-read inline from its live `SKILL.md` where it does not (`review-kludge`, `docs-humanize`) — never the snapshot path `list` prints. Do not hand-edit `args`.
3. **Never read a partial run as a complete one.** Name the missing agents and what they would have covered.
4. **Never link over a real directory**, and never force a refused link.
5. **Check `repoRoot` before resuming.** A run from another repository reviews the wrong diff and will look entirely plausible doing it.
6. **Yield after launching.** It is a background workflow like any other.

## A review runs on the provider asked for, or it fails loudly

**Why another provider.** Claude Code writes the change, so a swarm of Claude models reviews its own family's work. The user asked for reviews by a different model provider, with Codex as the default in every profile, and confirmed that work code may go to OpenAI. The Pi keeps Claude, because it has no Codex login. Its services also lack mise's tools on their `PATH`, which `run-codex.js` now works around. It gets that from `skill-env.sh`, keyed on `/etc/rpi-issue`, because the installer never overwrites an `environment.json` that exists.

**One pipeline, two ways to spawn an agent.** `run-codex.js` loads `workflow.js` and runs it with its own `agent()`, which calls `codex exec`. The lenses, the collapse, the panels and the counts are therefore the same code for both providers. A second copy of the pipeline would drift.

**A Claude agent that relays to Codex was rejected.** Each Workflow agent writes about 61K tokens of context before it reads a line (measured below), so a relay pays the full price of a Claude review and adds Codex on top. It would also retype the diff and the findings, and it could answer in place of a Codex call that failed. With no Claude agent in the path, it cannot. `codex exec review` was rejected too: it takes no `--output-schema`, and it would drop the lenses and the skeptics.

**A dead swarm used to read as a clean review.** With every agent failing, `workflow.js` returned `0 confirmed`, the answer a clean diff gets. A second provider makes that likely, because a login or a usage limit fails every agent at once. The script now throws when every lens died and names each dead lens in `failedLenses` otherwise. That covers Claude runs as well.

**What was measured on Codex CLI 0.180.0.**

- `codex login status` exits 1 when only `CODEX_API_KEY` is set, so it proves a saved login and nothing about a key. A wrong key shows only at the first real call, as a `401`.
- The sandbox was tested on macOS only. On Linux, the check that runs before every review is what catches a sandbox that does not start or does not hide files.
- Codex sends the output schema as strict, and OpenAI's strict format requires every property in `required`. `FINDINGS_SCHEMA` left out `category`, so it now lists it.
- mise's `codex` short name installed a bare binary one version older. The npm package carries its own `bwrap` and `rg` on Linux, so `mise/global.toml` names `npm:@openai/codex`.

**The saved login wins over the key.** The key bills per token even where the user's plan covers the use, so `run-codex.js` removes `CODEX_API_KEY` from the child when a login exists. It reads the key through `forge-token.py`, because only interactive shells source `~/.secrets`.

**`workflow.js` sets the tier, and `run-codex.js` only translates it.** The first version pinned no model, so the user's interactive Codex settings decided, and on the user's Mac, with nothing set, `codex exec` picked `gpt-6-luna` with effort `none`. Every call now carries `-m` and `--effort`. (`-c model_reasoning_effort` does the same and is deprecated in 0.180.0.) The mapping, checked on 2026-12-22:

| Tier | Codex | Why |
|---|---|---|
| `opus` | `gpt-6.2-sol`, `high` | OpenAI's [subagent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents) names Sol for agents that "plan, use tools, and check their work", and `high` for "reviewer or security-focused agents". Astra is stronger and costs four times as much. |
| `sonnet` | `gpt-6-luna`, `high` | The same guide names Luna for "fast, narrowly scoped agents" and says to start it at `high`. It costs a twentieth of Sol. Terra sits between them, and its description is about visual work and computer use. |

The [pricing page](https://learn.chatgpt.com/docs/pricing) lists both for ChatGPT Plus and higher and for an API key. Free and Go list only Luna, and there the `opus` tier has no model.

**Model names churn, so they are settings, and a dead name stops the review.** The defaults live in `skill-env.sh`. `environment.json.example` leaves them out, because the installer never overwrites a seeded file and a copied name would outlive the model. `run-codex.js` reads the login's own list with `codex debug models` before any agent starts. It exits 3 when a tier's model is missing, naming the setting. With a fake API key that command printed the list bundled in the CLI, so a key without access can get past it. The first agent then fails with `The '…' model is not supported` or OpenAI's own wording, and the runner stops every agent and exits 3 with the same message. A list it cannot read is not a failure, because the second check still stands. The list is not proof either way: one login was offered only Luna, and eleven minutes later, after its saved login was refreshed, Sol as well. So a refusal right after a plan change can be out of date.

**A reviewer reads untrusted code, so `isolation()` in `run-codex.js` shuts it in.** The runner itself has no sandbox, and it writes into the run directory. A reviewer that can write there can swap `result.json` for a link, and the runner then writes wherever the link points. The real CLI, 0.180.0 on macOS, ran shell commands sent by a local stub of OpenAI's API, which spends no tokens. Each argument closes a hole that was open without it:

- A permission profile in which the reviewer's own directory is the only place it can write: the default sandbox also opens `/tmp` and `$TMPDIR`, where every reviewer has its scratch directory.
- A closed home folder: `~/.secrets`, the Codex login and every other repository were readable.
- `TMPDIR` in the reviewer's own directory: with `/tmp` closed, the `mktemp` that the prompts ask for failed. The prompts name a path under `TMPDIR`, because the bare `mktemp -d` on macOS now picks a folder that is closed. `TMPPREFIX` too: zsh writes a heredoc to `/tmp`, so every heredoc failed.
- `inherit="core"`: `CODEX_API_KEY` and `GITHUB_PERSONAL_ACCESS_TOKEN` were in the environment of every command.
- `allow_login_shell=false`: a login shell read the user's profile file, and what that file exports came back in spite of `inherit`.
- `--ignore-rules`: a command that the user's own Codex rules allow ran outside the sandbox.
- `--ignore-user-config`: `writable_roots` in the user's file opened the run directory again. `model_provider="openai"` alone did not keep the diff at OpenAI either, because `openai_base_url` moves that provider, and the prompt went to the planted address. `codex debug models` and `codex sandbox` have no such flag, so `ONLY_OPENAI` pins both addresses for them. With an address planted in the user's file, the first sent the login token to `openai_base_url`, and the second to `chatgpt_base_url`.

Both logins still work without the user's file. A login kept in the system keychain through `cli_auth_credentials_store` was not tested.

**How the home folder is hidden.** Codex's [permission profiles](https://learn.chatgpt.com/docs/permissions) can deny reads, and the older `sandbox_mode` cannot. The two do not combine: passing `-s` makes Codex ignore the profile, so the runner never passes it. Measured on 0.180.0 for macOS, through `codex exec`: a command, `view_image` and a hard link were each refused a denied file. A `sandbox_mode` of `danger-full-access` in a lower config layer did not reopen it.

- On macOS the profile lists what a reviewer may read: `:minimal`, the folders at the top of the disk except the one that holds the home folder, the installed tools, the repository and its `.git`. The rest is closed, and so is an entry that appears later. The deny list before it named only the entries that existed when an agent started. Without `:minimal` every command aborted, and without the folders at the top of the disk node did not start.
- **On Linux the deny list stays, and an entry created after an agent starts is readable there.** Codex's Linux sandbox builds a list of allowed places from an empty file system, and no Linux machine was at hand to show that git and the tools still work in it. A glob does not close the gap: that sandbox expands one once, when the command starts. To settle it, drop the platform test in `readable()` and run one review on Linux.
- The deny list names the entries of the home folder one by one, and never the folder itself. With the folder denied, git could not stat the path down to the repository and every git command failed.
- `TOOLS_IN_HOME` stays readable, so a reviewer can run the project's tests. It lists tool folders that hold no credentials. It names `~/.cargo/registry` and two folders of `~/.local/share/uv`, and never their parents, because `cargo login` and `uv auth login` save credentials there.
- `GIT_CONFIG_GLOBAL=/dev/null`: git stops with an error when it may not read `~/.gitconfig`.
- For a linked worktree, the shared `.git` directory stays readable and the main checkout does not.
- `codexEnv()` first makes the sandbox read one file and fail to read another, which it plants in the home folder for that moment. A Codex that does not know profiles, or a sandbox that does not enforce them, stops the review with exit 3.
- A repository that holds the home folder is refused, because hiding one would hide the other.
- The run directory has to be inside the home folder, where it is closed with everything else. It used to be a `mktemp -d` directory, where a reviewer of another repository could read the saved diff. Hiding the temporary directory entry by entry is not possible: one Mac had 38,000 entries in it. The scratch directories stay there, because `git init` in a scratch copy fails under a hidden parent. The runner deletes them when it ends.

**Codex must not describe the profile to the model.** By default it puts every denied path into the prompt, twice: 120 lines here, 21 of them in the main checkout of the worktree under review. In the first full run with the profile, 22 of 23 `gpt-6-luna` agents ran no command, and one wrote that "filesystem policy denies reads under" the reviewed repository. In the two runs before it, all 22 that finished had run commands, with a diff of the same size in one of them. `include_permissions_instructions=false` and `include_environment_context=false` remove both lists, and with them the names of the user's files, which went to OpenAI. Codex still sends the names of the user's Codex skills and the folder they are in. No live run has yet shown that the agents read files again. The part of the config reference we could read names neither key, and a version that drops one could bring its list back without an error. The prompts now say that the repository can be read.

Still readable: secrets inside the repository or its `.git`, files outside the home folder, and the target of a home-folder link that points outside it. What a reviewer reads goes to OpenAI.

**The installed checkout is trusted, and `workflow.js` runs from it with no sandbox.** So do `run-codex.js`, `skill-env.sh` and every hook, which the same checkout supplies through symlinks. A guard on one of these files is worth nothing, because the change that swaps the file can remove the guard. Somebody else's branch is reviewed in its own worktree under `~/.claude/review-worktrees`, and its copy of these files is read and never run.

**Stopping an agent kills its process group.** CLI 0.180.0 ends its own commands when it alone gets a `SIGTERM`, so the group kill covers a wrapper or a later version that does not pass the signal on. `SIGTERM` goes first, because it is what lets Codex end its commands, and `SIGKILL` follows ten seconds later from a detached shell, which outlives the runner. Its command is `kill -KILL -<pid>`: `dash`, which is `/bin/sh` on Debian and Ubuntu, refuses `--` before the group. The probes run the same way, with a limit of one minute: a model list that hung used to block the runner, its `SIGTERM` handler included. Each agent starts in a group of its own, so the runner's handler for `SIGTERM`, `SIGINT` and `SIGHUP` is what ends it. A `SIGKILL` to the runner leaves its agents running until they finish.

**A Codex run continues, and is watched, like a Claude one.** It had no journal at first, so a stopped run started again in full, `wfwatch` could not show it, and the skills carried a special case for each. None of that came from Codex: nothing had been built. Now:

- The run directory is named `wf_codex-XXXXXX`, and that name is the run id. The checklist label, the `Stop` hook and `wfwatch` take it as they take a Workflow's.
- `journal.jsonl` gets a `started` and a `result` line for each reviewer, and an `ended` line on every exit except a `SIGKILL`. A Workflow's state file does not exist here, so the `ended` line is what says that the run is over.
- `run-codex.js resume <run dir>` runs the whole pipeline again with the saved arguments and answers a reviewer from the journal when its key is there. The key covers the prompt, the schema, the model, the effort, and the base, merge base, head and clean state of the change. The diff alone was not enough, because reviewers open the files, and a commit can move code that the diff does not show.
- The prompts of `workflow.js` do not change between two runs on the same change. In 12 pairs of runs at scale 3, all 38 keys were the same each time. With half of the answers kept, 19 of 38 reviewers ran, and the findings were the same.
- Only a finished reviewer is kept. A failed one runs again.
- `resume` exits 2 while the review still runs. Two runners once shared one run directory: every reviewer in flight was paid for twice, and the first runner's `ended` line said that the second was over. `arguments.json` holds the process ID from the start, before `run.json` exists. The process must also name the run directory on its command line, so a reused ID does not block a resume.
- A short ballot is a finished answer, so a resume keeps it and the review stays incomplete, on both providers. Driven with a stub: the resume ran no reviewer and exited 4 again. Such a review starts again in full, and the runner's message says so in place of the resume command.

**A usage limit is an exit of its own.** Codex says `You've hit your usage limit` on stderr or in a `turn.failed` event, and every other reviewer is about to hit it too. So the first one stops the run with exit 5 and Codex's own words, and `autopilot` pauses on it. It used to look like any dead reviewer, and the advice was to run the review again.

**Codex is found where mise puts it.** A shell that does not load mise has no shims folder on its `PATH`, and the runner said that Codex was not installed. It now adds that folder at the end.

**The run writes its own record, because nobody else does.** Codex saves no transcript with `--ephemeral`, and the run is not a Workflow, so Claude Code writes nothing about it either. `tools/agent-watch` showed a Codex review as one shell command. The runner now writes two more things into its run directory. `run.json` has the fields of a Workflow manifest, plus the session and the process. `events.jsonl` of each agent has the prompt and then every event that `codex exec --json` prints.

- The record is not written into Claude Code's own session folder. That folder's format belongs to Claude Code, which also deletes it on its own schedule.
- With `--json`, Codex prints its events on stdout, and its stderr no longer says why it failed. The reason is in the `turn.failed` event, so the runner takes it from there, and falls back to the last line of stderr. A `401` repeats the refused key in that event, so the key is replaced in every line before it is saved.
- An event that cannot be saved does not stop the review. When the reviewer ends, `progress.log` says once that some of its events are missing, and why.
- A run started from a shell with no `CLAUDE_CODE_SESSION_ID` has no session to appear under. It runs as before, and Agent Watch leaves it out.
- `run.json` says `failed` for a run that was stopped, refused or incomplete. `result.json` stays the only answer to whether the review counts.
- A resume writes `run.json` again, for the session that asked for it, or for the first session when a plain shell asked. A resume that is refused leaves the old record. A reviewer that was kept gets a row in state `done` that names its first folder, where its events are. Agent Watch then shows the whole review, and not only the part that ran again.

## A review is whole, or it does not count

**What happened.** The skill told the orchestrating agent to size the swarm from a table and to trim a big diff by hand. An agent working on this repository ran a large change at scale 1 with a diff it had cut down itself, to save quota, and reported the result as the review. The prose had asked for the opposite. So the limits moved into code, where an agent does not decide them.

**The scale is worked out in `workflow.js`.** Both providers run that file. The passed scale can only raise it, and no flag lowers it.

| Change | Scale |
|---|---|
| At most 150 changed lines and at most 5 files | 1 |
| At most 1000 changed lines and at most 40 files | 2 |
| Anything larger | 3 |

The first row is the old table's. 40 files was the skill's own mark for a huge diff. About a third of the last 40 merges here passed 1000 lines. Scales 1 and 2 run the same six lenses and three votes, so the floor changes a run only at 3, which has eight lenses and five votes. An identical copy counts in full: collapsing it saves payload and makes the change no smaller.

**`run-codex.js` reads the change from git.** It used to take a `diff.txt` that an agent wrote. It now finds the merge base, copies the index into the run directory, adds untracked files to that copy with `--intent-to-add`, and diffs against it. The repository is not written. These details matter:

- The copy keeps the index's own timestamp. With a new one, git did not notice a file edited in the same second at the same size, and the file dropped out of the review.
- `--no-optional-locks` stops `git status` rewriting the repository's index.
- `core.splitIndex=false` and an object directory of its own: `git add` on the copied index still wrote a shared index file and an empty blob into the repository's `.git`. When a repository already uses a split index, git updates the shared file's timestamp on every read, and that remains.
- The head, `git status`, the file list and the diff are each read twice, and the head and `git status` come last. A commit that landed between the reads was once recorded as reviewed, and `git status` prints the same line for a second edit of a changed file. A file put back to its old content and then edited again was in the diff and not in the list, and every finding about it was dropped. When any of them differs, the run exits 2.
- `--branch`, for Incoming mode, compares the merge base with `HEAD`, and refuses a worktree that is not clean. A review worktree is used again, and a note left in it was once sent as the author's work. Leaving the note out of the diff was not enough, because reviewers open the files. That clean check counts files inside submodules too (`--ignore-submodules=none`, with `status.showUntrackedFiles=all` over the user's config). A local review does not.
- Every `git diff` here and in the skill's text carries the same flags. A color setting, a prefix, an external diff tool or a text converter in the user's git settings changed the output, and `workflow.js` refused it. `check-review-provider.py` runs each command of the skill under a hostile git config.
- `--submodule=short` and `--ignore-submodules=untracked`: with `diff.submodule=log` a submodule has no diff section, and `workflow.js` refused the change. With `ignore = all`, which a repository can set in `.gitmodules`, its new commit was not in the review at all.
- A base that shares no commit with the head is compared with directly.
- An untracked directory that is a git repository of its own, such as another worktree, is left out and named in the output. Git adds one as a `Subproject commit` line, and fails when it holds no commit.

It collapses only byte-identical hunks, keeps each file's header, and names every copy.

**Nothing is trimmed for size.** The Codex CLI refuses a prompt over 1,048,576 characters before it sends it, and delivers a shorter one whole. Both were measured on 0.180.0 against a local stub. A refused prompt fails every lens, so the run exits 1. A prompt under that limit and over the model's own window was not measured: OpenAI may refuse it, or Codex may compact it first, as the last paragraph of this section says.

**On the Claude path the agent still passes the diff.** A Workflow script cannot run git or read a file, so `workflow.js` can check only that the payload agrees with itself. It refuses a changed file with no section, a section for a file that the list leaves out, a hunk with fewer lines than its header counts, and a copy of a file that is not shown. It matches a section to a file by its exact name, and counts every section a file has: git shows a link that became a file as two. A copy note does not say which section it stands for, so a copy counts every section of its source. Two links that became files can then count some lines twice, which only raises the scale. A payload saved by an older version can hold a `[TRUNCATED: …]` note. It is refused with an instruction to start again, because that note never said what was left out in a form the script can check.

**A partial review is incomplete.** A lens that failed, a skeptic that died, or a claim that any skeptic skipped sets `complete: false`. One dead skeptic counts, because a usage limit reached during the run can leave a panel of three deciding on one vote. One skipped claim counts too: one refutation beside two silences used to drop a finding. In two live runs, 30 ballots skipped none of 105 claims, so this costs few reruns. `unverified` names each location where no majority was reached, and `confirmed` needs that same majority of the full panel, so no claim is in both. `run-codex.js` then saves the partial result and exits 4. `autopilot` blocks the apply and the merge, and continues the same review, or starts it again in full when a ballot was short. That is not a second swarm, because the one the flag bought has not arrived.

**A short ballot is asked for again.** Two skeptics of one run returned an empty ballot, and 38 agents' work did not count. `workflow.js` now asks such a skeptic again, at most twice, and names the claims it left out. The fullest of its ballots counts. One that is still short leaves the review incomplete, as before.

**Every prompt ends with the order to open the files.** The rule to inspect the code stood before the diff, which is 300,000 characters in a big review. Nothing checks that an agent obeys.

**Two providers get one change.** Codex reads git first and saves what it read, and Claude is given that text. Each used to read git at its own moment, with only the merge base in common.

**What an agent can still get around.**

- On the Claude path: drop a whole hunk, drop a file from both the list and the diff, or claim falsely that a file is an identical copy.
- On either path: pass a `--base` that is too recent. `result.json` records the base and the merge base, so this shows.
- Ignore the rule that an incomplete review blocks the merge. That gate is prose, because the forge knows nothing about this review.
- Edit `workflow.js` or `run-codex.js`.

Two gaps are nobody's choice. Reviewers open the live files, and a fix run goes on working in that tree, so an edit made during the review is in the files and not in the diff. And when a Codex reviewer fills its context window, Codex asks OpenAI to compact the conversation, and what the summary keeps of the diff is unknown. `model_auto_compact_token_limit` did not turn that off.

## Agent count is the swarm's cost, and a fix list is re-checked

**What a workflow agent costs before it reads a line.** Measured from the transcripts of past runs: every `review-code` agent's first request read about 12.7K tokens from cache and wrote about 61K, and three skeptics with byte-identical prompts each paid the full write. Workflow siblings share only the tools-and-system-prompt prefix (<https://code.claude.com/docs/en/workflows>), so the injected context is paid again by each agent. A run in a repository with a 12KB `CLAUDE.md` wrote about 24K per agent, which puts most of the gap on this repository's own `CLAUDE.md`. The diff was the small part. So the lever is the agent count, not the size of each prompt.

**`review-code` verifies one panel per file.** It used to run one panel of `VOTES` skeptics per `file:line`. Four past runs spawned 18, 24, 95 and 18 skeptics for 5, 4, 2 and 3 changed files. One panel per file, at most six locations, spawns 15, 12, 20 and 9: the 95-skeptic run had 19 locations in 2 files, which needs four panels of five. `review-kludge` already batched its critique for the same reason and for a better one: a skeptic holding several findings can see two that contradict each other. The cap bounds how far attention dilutes. A ballot can skip a claim, so a claim no ballot names is reported as unverified, never as refuted, and the script logs how many claims drew fewer votes than their panel had skeptics.

**The fix-list executors were the one unchecked stage.** `editor:fact-fix` and `editor:repair` apply an Opus checker's literal list on Sonnet. That is the brief-then-cheaper-executor pattern, and nothing read its output before it shipped. Each now gets one Opus re-check limited to that list, done when every item is resolved and nothing new is unsupported. One more fix and one more check are allowed, then whatever is still open is returned in `recheck.outstanding` and the skill prints it. A fix agent that dies leaves the original list open; it is never reported clean.

**Effort is pinned on one agent, not on the swarm.** A per-stage effort pin multiplies across the 10 to 25 agents of a run, and raising the adjudicators to `xhigh` was declined for that reason. The fix skills' single implementer runs at `xhigh` instead. It plans with each step tagged `mechanical` or `judgement` and written literally, and it may hand the mechanical steps to one Sonnet executor with a brief that names every path it may touch. It then reads the diff against the plan's `Done when:` line and allows one correction. Its report names every path the executor changed, because a run stages by name. A general-purpose subagent can spawn another, which is what makes that hand-off available.

**The advisor restatement reached every agent and was almost never written.** The rule sits in the user-level `CLAUDE.md`, and the recorded workflow transcripts show it in their injected context. Even so, counting real `server_tool_use` advisor calls, 11 of 38 `Agent`-tool subagent transcripts restated it, and 3 of 10 recent main sessions did. Workflow agents carry the advisor in their tool list, and none of the recorded runs called it. `tools/agent-watch/` looks for the restatement after the call, in the calling agent's own transcript (`src/advisor.ts`), so a parent cannot write it on a subagent's behalf. The rule now travels in every swarm prompt's shared clause and in every implementer prompt. The implementer carries the restatement in its report, and the main session relays it in a `Bash` description that starts `Implementer's advisor said:`, a prefix that agent-watch will never credit to the session's own advisor call.
