---
name: autopilot
description: The automated tail of fix-linear and fix-freeform — it commits, pushes, opens the MR, watches the pipeline and the review bot, addresses every comment, applies infrastructure plans and merges in the right order across stacked MRs when it is allowed to merge, verifies the change actually deployed after the merge, pauses itself gracefully when its quota window runs low and comes back when a session window resets, and arms the user's phone notifications as it takes over so it can reach them while they are away. It is on by default in every fix run, so it is usually reached by hand-off rather than invoked. Invoke it directly when the user says autopilot, put it on autopilot, auto mode, one-shot this ticket, take this end to end, handle it autonomously, ship this without checking in, drive it to merge, or runs /autopilot — including mid-run, where /autopilot with flags amends the run already in flight (take over the merge, turn on a diagram, hold a merge that was about to happen).
---

# Autopilot — The Automated Tail of a Fix Run

**This is a mode, not a task.** `fix-linear` and `fix-freeform` do the work; this skill adds the part they deliberately refuse to do — commit, push, open the merge request, work the review until it is clean, and merge it at the first moment that is actually safe — and changes nothing else about the run.

**It is on by default.** `fix_autopilot` is `true` on every profile, so the ordinary way to reach this skill is not for a user to type it: a fix skill hands the run over once the implementation, the commit message and the description are done. Being typed is the exception, and there are two of those — a direct `/autopilot <ticket or statement>`, and an `/autopilot <flags>` arriving mid-run to amend what is already happening.

The name is the contract, and it is worth taking literally. An autopilot holds a course somebody else set: it does not re-decide the destination, and it has no opinion about why the route was chosen. Everything from the branch to the description to whether a review swarm runs was settled before this skill was reached — it flies the plan it was handed, and the whole of its judgment goes into the part the fix skills leave undone.

**The standing instruction, scoped precisely: trust your judgment for everything after the code is written, and pull the user in only if absolutely needed.** That scope is the whole of it. Autopilot automates the *tail*; it does not close the fix skill's own gates. A vague ticket still gets a question, an ambiguous requirement still gets `AskUserQuestion`, and a plan worth seeing still gets shown — those happen in the fix skill, before this one is reached, and being unattended later is not a reason to guess earlier. From the commit onwards the user is away from the terminal but **not out of reach** — Remote Control is armed when the session starts and Step 0d arms the notifications, so a question raised mid-run reaches their phone and can be answered from it. Asking is therefore a real option rather than a dead end, and in a few places it is the right one; see **Asking mid-run** below. It is still not the default, because a question stalls the run until somebody answers it, so every judgment call you do make alone gets written down, because the record is what replaces the conversation you would otherwise have had. **Where it gets written down is fixed and narrow** — see **The decision record** below. It is never a comment.

**Parameter:** `$ARGUMENTS` — on a direct invocation, a Linear ticket identifier or a freeform problem statement, plus optional flags. On a mid-run amendment, flags only.

| Argument | Env key | Effect |
|---|---|---|
| A ticket id (`PLAT-123`) | — | Implement via `fix-linear`. |
| Anything else | — | Implement via `fix-freeform`. |
| `--merge [true\|false]` | `fix_merge` | `false` stops after the review is clean and the merge request is ready, without applying an infrastructure plan and without merging. |
| `--max-rounds N` | `fix_max_rounds` | Review rounds with the same reviewer before escalating. |
| `--autopilot [true\|false]` | `fix_autopilot` | `false` arriving here means the user has switched the tail off. See **Amending a run in flight**. |
| `--branch`, `--quick-description`, `--diagram`, `--review` | `fix_*` | The fix skill's. Forward them; do not restate a default for them here. |

**No default is written in this file.** Step 0 reads every one of them out of `skill-env.sh`, and a flag in the invocation wins. A bare flag means `true` — `/autopilot --merge` is `--merge true`, which is exactly how a user releases a merge they had been holding. `--merge` and `--max-rounds` are the two flags this skill owns, and the test is that no fix skill has an opinion on either: they describe **how far the automation goes**, not what the change is.

### What the mode owns, and what it inherits

Autopilot never does the meat of the work. A fix skill does, and by the time either of them has parsed the invocation, every decision a parameter expresses has already been made there.

So **it owns the automation and inherits the change.** It carries no defaults of its own — they all live in `skill-env.sh` alongside the fix skills' — and it never re-decides a question the fix skill already answered. A default this skill restated would be a default it eventually contradicted, so it restates none.

**`--branch` is the fix skill's, and there are no exceptions, including the ones that look like safety.** It is tempting to force `new` on a freeform run so that a merge request exists to review — and it is wrong, because that judgment was already made, and made better, inside the fix skill: its escalation checks force a feature branch when the change touches Terraform, when the default branch is protected, or when the tree is dirty. If `default` survived those checks, it survived them on this repository's own terms, and this skill is not better placed to overrule it than the skill holding the checks. "I would have chosen differently" is never sufficient, and neither is "I would have felt safer". A `default` run is a short run: Step 4a pushes and ends.

### Three ways in

1. **By hand-off — the normal one.** A fix skill finishes its implementation, its commit message and its description, and invokes this skill with the run's resolved flag values. The branch, the worktree and the commits already exist. **Start at Step 2**; do not invoke a fix skill, because the one that just handed over is where you came from.
2. **Directly** — `/autopilot <ticket or statement>`, with no fix skill run yet. A mode has nothing to qualify on its own, so **Step 1** picks `fix-linear` for a ticket id and `fix-freeform` for anything else, and that skill's flow then governs the run exactly as if the user had typed it themselves — including its interactive gates. It will hand back here at Step 2 by itself.
3. **As an amendment** — `/autopilot <flags>` while a fix run is already in flight. See the next section. This is the only route that changes a decision rather than acting on one.

Routes 1 and 2 converge on identical behaviour from Step 2 onwards, and neither is the "real" one. A user who types `/fix-linear PLAT-123 /autopilot` has written a redundancy, not a mistake: autopilot was already on. Strip the token, apply any flags it carries, and say nothing further about it.

### Amending a run in flight

`/autopilot <flags>` during a fix run is an **amendment to that run**. It is not a new run, not a restart, and not a question to put back to the user — they have told you something, and the only thing owed back is one line saying what changed and what it caused to happen now.

Three rules govern every amendment, and a fourth that is easy to forget: **arm the notifications if they are not armed yet** (Step 0d). An amendment is often the first moment the run became unattended, so it is often the first moment arming is owed.

Three rules govern every amendment:

- **Only the flags they named change.** Every other flag keeps its **current run value**, not the machine default. This is the one thing an amendment gets wrong most easily: re-reading `skill-env.sh` and starting from its values would silently revert an earlier amendment, which is worse than ignoring the new one.
- **An amendment never re-does a completed step for its own sake.** It changes what happens from here, plus the specific catch-up each flag names below.
- **Record the new value next to the run state**, the same way Step 0 did. `--merge` in particular is read hours later, at Step 9.

| Flag | Arriving late | What to do |
|---|---|---|
| `--merge true` | any time before the merge | The common case: the user has got their go-ahead. Re-check the Step 9 gates and merge as soon as they pass. If the run has already parked at "ready", resume it — do not wait for anything else. **On an infrastructure change, re-enter Step 8 and apply before merging**: a held run never posted the apply comment, so merging straight from here merges a plan that was never applied — the same failure Step 9 refuses to arm auto-merge for. |
| `--merge false` | before the merge | Hold. Do not arm auto-merge, and **disarm one that is already armed** — an armed auto-merge fires on green and will beat this instruction. Where the repository cannot arm auto-merge at all there is nothing to cancel and the run was going to merge directly (Step 9), so holding is simply not making that call. **On an infrastructure change it also holds the apply** — if the apply comment is not yet posted, do not post it, and if the apply has already run, say plainly what is applied and do not try to unwind it. After the merge has landed, say plainly that it is already merged and do not revert it. |
| `--max-rounds N` | any time | Applies to rounds from here. A run already past the new cap escalates at the next round rather than retroactively. |
| `--diagram true` | any time | Generate and attach it now if the code has settled, otherwise at Step 8b as usual. If the merge request is already merged, publish it anyway and put the link in the ticket and the report — a diagram is still worth having after the fact, and `changes-diagram` Step 2 documents the base to use once the branch is gone. |
| `--diagram false` | any time | Skip the Step 8b attach. Never delete one already attached. |
| `--review true` | before the merge | Run the swarm now against what is pushed (Step 5b), and feed its confirmed findings through `fix-feedback` as a fresh round. This is the amendment most likely to arrive with `--merge false` beside it, and the pair means *hold on, let me see it reviewed first*. |
| `--review false` | before the merge | Stop starting new swarm rounds. Never discard findings already posted to the merge request — they are the reviewer's now. |
| `--quick-description false` | after the description exists | The user wants the thorough version. Re-run `changes-description` with no flag — the full panel, which yields the turn until it reports — and replace the description on the merge request, then **re-append the decision fold**, which the replacement drops. |
| `--quick-description true` | after the description exists | A no-op. Nobody wants a hand-written rewrite of text a panel already produced; say so in one line. |
| `--branch new` | before the push | This is the fix skill's own escalation path and it is always available: cut the branch, move the commits (its "escalating after work has already started" step), and carry on. |
| `--branch default` | after a feature branch has commits | Refuse, in one line. Escalation is one-way within a run, and the commits live on a branch created for a reason. |
| `--autopilot false` | any time | Stop the automation where it stands and report. Leave the branch, the merge request and the threads exactly as they are — **never delete a pushed branch or close a merge request** to honour this. It means *stop driving*, not *undo*. |
| `--autopilot true` | on a run that had it off | Engage from Step 2: commit if needed, push, and carry on as normal. **Check the notifications first** (Step 0d) and arm them if `armed_at` is absent — a fix run armed at its own Step 0 whatever `--autopilot` said, so on that route this is a confirmation; on work that was never a fix-skill run, nothing has armed them. |

### Asking mid-run

The premise this skill was written on was that from the commit onwards there is nobody to ask. That is no longer true. Remote Control is armed when the session starts, Step 0d arms the notifications, and `notify.py` fires on `PreToolUse` for `AskUserQuestion` — so a question raised mid-run lights up the user's phone and can be answered from it, as can a permission prompt. **Asking is a real option now, and in a few places it is the right one.**

It is still not the default. A question **stalls the run** until somebody answers it, and the user may be asleep, in a meeting or at dinner — the thing that makes autopilot worth having is that it finishes. So most calls still get the most defensible option and a ledger line. Ask where getting it wrong is the expensive outcome, not where the answer would merely be interesting:

- **Anything irreversible or chargeable.** The Step 10c hazards: a step that interrupts other people, a one-way data migration, anything that spends money, a target the change request never mentioned.
- **A fork where both ways are defensible and one is expensive to undo.** A ledger entry explains a wrong turn; it does not undo one.
- **A decision from the Step 11 escalation list that the run could act on immediately** — a product or policy call, a merge conflict whose intent is unclear. Asking keeps the run alive where stopping would have killed it.

**The budget is never one of them, and neither is a flag the user already set.** Those are the two that look like judgment calls and are not. A quota reading is decided by Step 0c's table, whose only two answers are *pause* and *carry on* — asking the user whether to spend their own remaining quota hands back a decision this skill has already made, and it stalls a run that was handed over precisely so it would not need them. A flag belongs to whoever set it: `--review true` means the swarm runs, and noticing that it is expensive is not grounds to put it to a vote (Rule 7). Both happened on one run, together — it stopped at `weekly 85%` to ask whether to spend a review swarm, with an approved change request one step from the merge, while the user was in the middle of something else. The cost of asking is not the tokens; it is that the run stops being autopilot.

Three rules keep the ask usable from a phone rather than theatrical:

- **The question has to stand alone.** It is read on a lock screen and answered in an app, with no diff, no terminal and no scrollback. An option that says "as discussed above", names a file the user would have to open, or needs two paragraphs of context weighed against each other is unanswerable. Restate what is needed inside the question and keep each option to a line.
- **Ask before starting, never halfway through.** A question raised once an apply has begun or a migration is part-done has nothing useful to offer either answer.
- **Never ping alongside it, with exactly one exception.** The hook already notifies on the question itself — `notify.py` sends the question's own text as the notification body, and does so on an unarmed session, so the question is its own push. A `ping` on top is the same message twice, and the second one trains the user to stop reading both. **The re-auth gate below is the exception**, and nothing else is: every other question here is answered from a lock screen in thirty seconds, while a re-auth is answered by physically reaching a machine and running a command. That is worth waking the user twice for, and the ping is the copy that survives in the thread, with the command in it, after the question has been answered and gone.

**A question that was asked and answered earns no ledger entry.** That decision was the user's, made on the record, in the session. The ledger is for the calls made alone.

**Never ask and then proceed as though it had been answered.** If the question is worth the stall it is worth the wait; if it is not worth the stall, decide it and record it.

### The re-auth gate

A credential this session cannot renew is not a problem to solve. It is a question with one answer, and the answer belongs to the user.

**The trigger is naming the credential, not failing twice.** The defect this gate exists for is never failing to notice — a run knows perfectly well what `invalid_rapt` means. It is noticing and then spending the next half hour hunting for a route around it, arriving at something worse than what it replaced and usually resting on a guess. So the moment a command fails for a missing or expired credential **and you can say which one**, you are already past the threshold: that recognition is the stop, and Rule 4's *read the log and classify it first* has already been satisfied by reading it. A second attempt settles nothing here.

What the trigger looks like, so it fires rather than being reasoned about: `invalid_grant` or `invalid_rapt`, any message telling you to run `gcloud auth login` or `gcloud auth application-default login`, `Reauthentication required`, `ERR_PNPM_FETCH_403` from a registry behind a minted token, a `401` or `403` from the forge API, a non-zero auth-status check on whichever adapter `skill-env.sh` resolved, an expired cluster credential, `Resource not accessible by integration`. The list is not a filter — anything meaning *log in again* is in it.

**Four things, in this order, in the same turn:**

1. **Say it in the reply**, with the exact re-auth command in a fenced block of its own. This is the one shape of command that is genuinely the user's to run, so it is Rule 14's own carve-out rather than an exception to it: the credential is one this session cannot see.
2. **Record the blocker on the run checklist**, against whichever item is in flight — `implement=in-flight:waiting on gcloud ADC re-auth`. The page is the only place that survives a compaction, and a run blocked on a login with nothing saying so on the page reads as a run still working.
3. **Send a `permission` ping** — the level the `ping` skill already maps `auth` to — naming the credential and carrying the same command. This is the exception named in **Asking mid-run**: a re-auth is answered at a machine rather than on a lock screen, so it earns the second message.
4. **Call `AskUserQuestion`** — header `Re-auth`, options `Yes` and `No`, and a question reading `Have you reauthenticated? <what expired> — run: <command>`.

**The question carries the credential and the command because the question is its own notification body.** `notify.py` returns the `AskUserQuestion` text verbatim for the push, so a bare *Have you reauthenticated?* reaches a lock screen saying nothing about what to re-authenticate. The two options stay `Yes` and `No`; everything the user needs goes in the question's one line.

**`Yes` is verified once, with the command that failed.** An answer is a claim, and checking it costs one command — the *same* command, not a cheaper substitute and not a variant. Still failing means the wrong account or the wrong project, which is the common case and not something to guess at: say what it printed and ask again. Never a third variation.

**`No` does not continue past the gate.** No retry, no substitute command, no second credential path, no other account. Work that genuinely does not need the credential may carry on — code, commit message, description — but the credential-dependent step stays open and named: never faked, never reported as done, and never *cannot observe* upgraded into success. If nothing left can proceed, say which items are blocked and on what, then pause, which is what Rule 2 already requires of a turn with nothing armed.

**What is banned, named rather than implied**, because every one of these has looked reasonable from the inside: deriving a new way around the credential at runtime; a second credential path, a different account, or a token read out of somewhere it was not offered from; switching the verification off; downgrading it to a check needing no credential and then reporting *that* as the check; and declaring the change unverifiable without having told the user, since the honest ceiling is reportable and silence is not.

**A fallback this file or the calling skill already names is not a workaround.** The borrowed `node_modules` tree and the provider-free Terraform harness in the fix skills are recorded, measured techniques — use them, after the gate has fired, and report their ceiling honestly. The whole section turns on that distinction: a technique somebody wrote down and a technique invented at 2am under token pressure are not the same kind of thing, and only the second one is what the user is complaining about.

**There is no `Stop` hook interlock behind this, deliberately.** The plan gate and the checklist gate work because a script writes a marker a hook can read. Nothing reachable from a hook observes a semantic authentication failure, so a marker here would be invented rather than derived, and the false confidence that buys is exactly what *cannot observe is not success* exists to prevent. This is a rule the run keeps, and the ping plus the question are what make keeping it visible.

### Code fixes go to the implementer

This session runs on Sonnet, so it writes no code itself. Every code fix goes to the fix skill's `implementer` agent with `SendMessage`, loaded with `ToolSearch` (`select:SendMessage`): Step 7's real failures, a conflict that needs a code decision, and the fixes `fix-feedback` makes in Step 6. If no `implementer` answers, spawn a fresh one as `fix-feedback` Step 7 describes, with the plan page URL and the diff. Read `git diff` when it returns. The commit, the push, every forge call and the re-auth gate stay here. When this skill already runs inside a subagent, or the `Agent` tool is unavailable, make the fix inline and say so in one line.

### The run checklist

A run composes a dozen skills in a fixed order and has to remember, unprompted and across a context long enough to be compacted, everything it still owes. **This file is not that memory.** The arming instruction is in it twice — Step 0d and Important Rule 12 — and a real run skipped it anyway. A third sentence would not have helped; a thing the run reads and ticks does.

So the run keeps a checklist, and the checklist is a **published page**. `~/.claude/scripts/run-checklist.py` renders and publishes it, and the page embeds its own items as a JSON block, so reading the artifact back hands the run its obligations as data rather than as prose to parse. Run `run-checklist.py rules` for the subcommands and the guarantees; it is generated from that script's own source.

**The page is the source of truth, not the context window.** Re-read it at **every step boundary and after every notification wake**, and update it in place as items complete.

**Updating it is one command, and that is the whole point.** `tick` reads the items, sets the states, validates, re-renders and publishes against the recorded hash in a single call:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  commit=done 'pipeline=in-flight:a Monitor on the change request' --publish
```

`ID=STATE` for each item, where the text after a colon is **what it is waiting on** for `in-flight` and the **note** for anything else. An id the page does not have is an error naming the ids it does have, so a typo fails loudly instead of leaving the item behind. Leaving `in-flight` clears `waiting_on` by itself, so a finished item cannot keep advertising a blocker that is gone.

**Run it in the same tool-call batch as the step it records.** This is the rule that actually keeps the page true, and it is written against a measured failure: on the very run that built this feature the page was published at the commit and then left untouched through the push, the change request, a review verdict and a swarm launch — it still read `commit: in flight` while the review was running, and the user had to say so. Nothing was forgotten in principle; three steps were skipped in practice, which is why the update is now one step. **A turn that ends with the page describing an earlier step than the run has reached is a defect**, in exactly the way a turn that ends with nothing armed is — and the stamp on the page is what makes it visible to the person refreshing it.

**The user refreshes one link and sees where the run is.** That is the whole reason this is a published page and not a file in the scratchpad: it is readable on a phone, mid-run, by the person who is not watching the terminal. So the page carries a per-item state and an updated-at stamp, and a refresh that shows a later stamp is what proves it is live rather than frozen.

| Profile | `artifact_store` | First publish | Every later write |
|---|---|---|---|
| home | `auto` → mnemosyne | `run-checklist.py publish`, which is `publish-artifact.sh --purpose tasks` | the recorded hash becomes `--update`, so the URL holds |
| work | `claude` | the **Artifact** tool, on the rendered page, then `run-checklist.py open <url>` | a publish with the same `url` |
| anything with no store | — | exit `3`, so the rendered file stays local | rewrite that file |

`--purpose tasks` is the whole of the configuration: the script looks up `tasks_folder` itself, omits the folder flag when that key is empty, and publishes the page **public** — a private artifact is a 404 to everybody but an admin, which is the one reader this page does not need to reach. Never pass `--folder` with a name of your own.

**The link must never change for the life of the run.** It is written into the change request description once, early, and the user keeps it open. So the first publish records the page's identity — the mnemosyne hash, or the Artifact tool url — in the run state, and **every later write is an update against that identity**. A second plain publish is a defect, not a cosmetic one: it mints a new link, leaves the one in the description frozen at step one, and nothing reports that it happened.

**Exit `3` means this machine has no self-hosted store.** That is an ordinary answer, not a failure: keep the rendered file, say so in one line, and carry on. Never guess at another store. A publish that fails mid-run must not lose the checklist either — the items are in the run state, so say the page is stale rather than letting a stale page pass as current.

**What each item carries**, because an item that names only the obligation is not checkable:

- the obligation, in one line;
- **the skill that discharges it**, by name — `changes-description`, `review-code`, `changes-diagram`, `fix-feedback`, `ping`;
- **what it applies to** — which branch, which change request, which part of the diff;
- **what it is waiting on** — a workflow run id, a `Monitor`, a scheduled wakeup, or a human;
- **who takes it** — empty for you, or `user` for a step only the user can take, which the page shows as *you*;
- **what it comes after** — the earlier item ids `tick` refuses to start it ahead of;
- its state: `pending`, `in-flight`, `done`, or `skipped` with a reason.

The template is seeded from the **resolved flags**, so the page can neither list a diagram this run will not draw nor omit a merge it will perform. **Arming is item 1.**

**The page names the next item, so take it from there rather than from memory.** The page, every `tick` and the session marker name the next item you can start and what waits on the user. That line is informational: it adds no hold and changes no verdict. A run that spans several repositories, or waits on the user part way, carries the whole sequence on this one page. The fix skills' plan approval step declares it with `--stack`, a `slug` and `path` per stage, and `run-checklist.py add` for every step the template does not seed. A step found mid-run gets the same `add`.

**Adopt the existing checklist; do not publish a second.** On a hand-off the fix skill published it and handed over the items file, its url and its hash — use them. The items file is the one to keep hold of: besides the obligations it carries `plan_page`, which Step 4b writes into the change request's description. On a direct invocation the fix skill called at Step 1 does the same. The one route with no checklist to adopt is a mid-run amendment arriving on work that was never a fix-skill run, and that is the only route that publishes one here.

**That route gets the command, because a step prescribing nothing runnable prescribes nothing.** Seed it from the flags Step 0 resolved — including the ones the amendment just changed — and from the state the work is already in:

```bash
~/.claude/scripts/run-checklist.py template \
  --title '<the change in a few words>' \
  --repo '<repository name>' --branch '<the branch the work is on>' \
  --ticket '<the ticket id, or omit it>' \
  --request-name "$(~/.claude/scripts/skill-env.sh get change_request)" \
  --branch-mode new > <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json
```

Add `--review`, `--diagram` and `--merge` for each of those flags that resolved true, `--claim` when `merge_claim_label` came back non-empty, `--iac` when the branch carries an infrastructure plan — which on this route you can see, the work already existing — and `--branch-mode default` on a run committing to the default branch. Record the `url=` and `hash=` it prints; every later write is an `--update` against that hash. That first publish opens the page in the browser. On exit `3`, publish with the **Artifact** tool and run `run-checklist.py open <url>` once.

**Then tick what the work has already discharged, in one command**, before anything else. An amendment lands on work in flight, so the page is seeded describing a run at step one while the commits, the change request and sometimes the review already exist — and a page that wrong is worse than the absence it replaced, because `standing()` reads it as a stalled run with everything still outstanding. `reconcile` derives the forge-observable ones; `arm` and `plan` are yours to tick from what has actually happened, and `plan=skipped:<reason>` is the honest answer where this work never had a plan gate.

### The decision record

An unattended run makes calls a reviewer never got to weigh in on, and those calls have to survive the run. That record used to be posted as its own comment on the change request, written at the moment each decision was made, with no format and no budget. It was the right information in the wrong place in the wrong shape: a wall of unedited prose, the first thing a reviewer sees, ahead of the diff it is talking about.

**So capture and publication are separate, and they happen at different times for different reasons.**

**Capture as you go, locally.** The instant you make a call nobody reviewed, append one line to a ledger in the session scratchpad — not to the forge. Writing it at the moment is not a style preference: a ledger reconstructed at the end of a two-hour run is reconstructed from memory, and the entries it invents are indistinguishable from the ones it remembers. Nothing about this is visible to anybody yet.

**Publish into the description as soon as there is anything to publish, and keep it current.** The fold lives at the **end of the change request description**, inside a collapsed `<details>`. It goes in the moment **both** of its preconditions hold — the change request exists and the ledger has its first entry — and it is rewritten at the step boundary after the ledger has **grown** since the last write. That is one question asked at a point the run already stops at: *has the ledger grown since the fold was last written?* No means nothing happens; yes means one edit.

**Step 4b is the earliest and the only free one.** The description exists from Step 3 and reaches the forge at Step 4b, so entries already in the ledger go in the **same edit** as the `**Plan:**` and `**Run checklist:**` lines, at no extra round trip. **Step 11.3 is the last refresh, not the publication** — it catches the decisions made in Steps 9 and 10, and on a run whose first decision came after the last boundary it is also the first publish.

**This used to be a single write at Step 11.3, and there it could not do its job.** Step 9 merges, **Step 9a deletes the source branch** and the change request closes, so on `--merge true` the record landed on a closed request nobody opens — the whole of the reason it is written down, delivered to nobody. The reason the file gave was false in a way worth naming, because it is the mistake to avoid rather than a detail of the old behaviour: it said Step 11 was *the first point at which a description exists to append to*. It is not. `changes-description` runs at Step 3 and Step 4b opens the request with that description. What is true is that publishing at **capture time** has no description for a decision made before Step 3, which is what forced the original comment — and that justifies *not before Step 4b*, never *at the end*. Step 4b had already written the argument down for a different link: a link that appears once the run is over cannot be refreshed during the run, and a reviewer wants it **before** reading the diff.

**Refreshing replaces the fold; it never appends a second one.** Find the `<details>` whose `<summary>` begins `Relevant Decisions (` and replace it whole; append only when there is none. Match that **prefix** rather than the full summary, because the count moves on every refresh. That makes the write idempotent by construction, which matters most on a resumed run: `unpause` no longer has to remember whether the fold was published to avoid duplicating it.

**The fold is always last in the description.** Step 8b's `**Diagram:**` line goes **above** it when one is already there, rather than after it. Two edits that both append to the same description need one of them to own the final position, and this is the one that grows.

**An entry that has been published is never removed.** The eight-entry ceiling below is a signal the filter was not applied, so apply the filter to each entry **as it enters the ledger** and fix an over-long fold going forward. Re-filtering on a refresh would delete a line a reviewer has already read, which is worse than a fold one entry too long.

**The merge tick is gated on this item, so the record cannot be skipped quietly.** `run-checklist.py tick` refuses to put `merge` or `ready` in flight or done while the paired `ledger` item is still `pending`. Both ways through fit in the same command as the tick they unblock — `ledger=done` once the fold is published, or `ledger=skipped:<reason>` for the empty ledger Step 11.4 has to tick anyway. The gate exists because prose here would be the third sentence: this skill stated its arming instruction twice and a real run skipped it regardless.

**Never post the ledger as a comment**, on the change request or on a thread, not even when the description edit fails. If the edit fails, say so in one line, carry the ledger in the Step 11 report, and move on — a comment is the surface this record is specifically not allowed to use, and a failed append is not a reason to use it.

#### What earns an entry

This is the part that decides whether the fold is four useful lines or a wall, and it matters more than the formatting.

**An entry earns its place only if a reviewer could reasonably have decided differently.** Apply that test to every line before it goes in, and delete the ones that fail. These all fail:

- Anything that followed an existing pattern, convention or lint rule. Matching the codebase is the default, not a decision.
- Anything the ticket, the problem statement or the spec already said to do.
- Anything a reader learns faster from the diff — which file was touched, what a function was renamed to, that tests were added.
- Anything that would be equally true of any run: "ran the tests", "kept the change minimal", "followed the no-comments rule".
- Anything already recorded where it belongs. A `fix-feedback` thread reply **is** the record of that decision, sitting on the thread it concerns; repeating it in the fold is duplication, and the thread is the better surface.

What is left is the real set: an ambiguity resolved one way when the other way was defensible, a scope boundary drawn, a failure classified as flaky rather than real, an alternative rejected, something deliberately not done.

**More than about eight entries means the test was not applied.** Do not raise the cap — re-apply the filter and keep the ones a reviewer could argue with.

#### Format

One fold, last in the description, below the diagram link if there is one:

```markdown
<details>
<summary>Relevant Decisions (4)</summary>

- **Dropped the retry on 409** — the handler is already idempotent, so a retry duplicates the write. Capping at three was the alternative; it hides the bug rather than fixing it.
- **Left the legacy `v1` path in place** — two callers outside this repo still use it. Removing it belongs in its own change.
- **Treated the `e2e-billing` failure as real** — it failed the same way twice, on the same assertion.
- **Did not backfill historical rows** — the ticket scopes to new writes, and a backfill needs a maintenance window.

</details>
```

Rules, all mechanical:

- **One bullet per decision.** A bolded lead naming the decision in at most eight words, an em dash, then the reason. Name the rejected alternative when there was one, in the same bullet.
- **At most 25 words after the bold.** Over budget means cut, never means run on. Cut the reasoning before the decision — a reviewer who disagrees will ask.
- **No preamble, no heading, no closing sentence.** The `<summary>` is the only label. A sentence introducing the list is a sentence nobody needs.
- **The count goes in the summary**, so the fold can be judged without expanding it.
- **The summary line is exactly `Relevant Decisions (N)`.** Do not reword it per run, and do not describe the list as unreviewed, made alone, made autonomously, or made without review. The reader is being handed the judgment calls behind a change, which is an ordinary thing a change request carries; a label that frames them as a gap in process invites the reviewer to read the diff as something that got less scrutiny than it did, and it is the author of the change who wears that. The run's own autonomy is reported to the user in the Step 11 report, where it is a fact about the run rather than a disclaimer on the change.
- **Zero hard-slop phrases.** The mechanical list lives in `docs-humanize`'s `HARD_SLOP` — `leverage`, `utilize`, `facilitate`, `seamless`, `in order to`, `plays a crucial role`, `it is worth noting`, `empower`, and the rest. Check the ledger against it before publishing, matching a **whitespace-flattened** copy so a line break inside a phrase cannot hide it. These are the phrases that make a generated block unreadable, and they are the reason this record needs a budget at all.
- **Past tense, active, first word a verb.** "Dropped", "Left", "Treated", "Did not" — never "It was decided that".
- **An empty ledger writes nothing and removes nothing.** A run that made no unreviewed calls says nothing: never publish an empty fold, and never pad one to look thorough. **An empty ledger must also never rewrite a fold that is already there**, which only became a hazard once a refresh replaces instead of appending — the scratchpad ledger is session-scoped and reaped by the OS, so a resumed run whose `pause` state never inlined the text has an empty ledger and a published fold, and a blind refresh would delete a record a reviewer has already read. No entries means skip the write. Tick `ledger=skipped:no unreviewed calls` so the page records that the record was owed and legitimately empty, which is also what releases the merge tick.
- **The count in the summary moves between refreshes, and nothing else about the fold should.** A refresh rewrites the whole block, so the bullets a reviewer already read stay worded as they were — an entry is edited only when it was wrong, never to read better.

**The fold sits outside the description's word budget.** `changes-description` measures its prose mechanically and the ledger would blow that budget, which is exactly why the fold is appended afterwards rather than handed to that skill as input. Do not ask it to include the ledger, and do not count the fold against its budget.

**A regenerated description loses the fold.** If a `--quick-description false` amendment re-runs `changes-description` and replaces the description, write the fold back afterwards from the ledger, which is still on disk. The ledger is the source of truth; the fold is a rendering of it, which is why a lost fold is recoverable and a lost ledger is not. **It loses the plan link and the run checklist's link the same way**, and those are worse because nothing later re-adds them: put both Step 4b lines back in the same edit, from `plan_page` and the url in the items file.

**On a `--branch default` run there is no description**, so the ledger goes into the Step 11 report and the ticket comment instead — same filter, same budget, same bullets, minus the fold, since there is nothing to collapse it inside.

### `--merge false` is the flag to actually honour

`--merge` decides where the run stops, and it is the one flag whose `true` value does something irreversible. `true` means this run merges as soon as it is genuinely safe. `false` means the change wants a human's eyes before it lands: drive it to a green pipeline, a clean review and a ready change request, then **stop and hand them the link**. Do not arm auto-merge, do not merge because the review came back clean, and do not treat a quiet reviewer as consent. A run that merges under `--merge false` has done the one thing the user explicitly reached for a flag to prevent.

**On an infrastructure change the flag holds the apply too, which is Step 8 and is the easiest thing to miss from here.** An apply mutates real resources, so it is the landing rather than a step towards it: `--merge false` means neither the apply nor the merge happens, and the run hands over a reviewed change whose plan is still unapplied. Step 8 carries the argument and the consequences, including that a required apply check stays red on purpose.

On the work profile `fix_merge` is `false` by default, which means the ordinary run there *always* stops at a ready merge request, and `/autopilot --merge` is how the user releases it. Read the flag early and record it next to the run state, not just at parse time — the merge decision is made hours later, in Step 9, by which point it is easy to have forgotten.

## Step 0: Resolve the Environment — do this before anything else

Nothing in this skill may hardcode a forge, a reviewer's name, or an artifact store. Read them:

```bash
~/.claude/scripts/skill-env.sh check
```

The values that matter here:

| Key | Used for |
|---|---|
| `forge`, `api_script` | Which API helper to call for every forge operation. |
| `change_request`, `change_request_short` | What to call the thing in everything you write and say. |
| `review_bots` | Whose threads are AI review feedback. |
| `review_job` | The CI job to re-run to request a fresh review. |
| `operational_bots` | Whose comments are plumbing and must never be treated as review feedback. |
| `iac_bot`, `iac_plan_marker`, `iac_apply_marker` | The infrastructure apply gate. |
| `require_human_approval` | Whether a bot approval alone may merge. |
| `artifact_store` | Where the diagram and the run checklist go. |
| `tasks_folder` | Which folder the run checklist is filed in, on a machine with a self-hosted store. Empty means no folder, never a name to invent. |
| `default_remote` | The remote to push to, and to delete the source branch from at Step 9a. |
| `fix_merge`, `fix_max_rounds` | This skill's two flags, when the invocation did not set them. |
| `fix_branch`, `fix_quick_description`, `fix_diagram`, `fix_review`, `fix_autopilot` | The fix skill's flags. **On a hand-off, take these from the values the fix skill passed, not from here** — it already resolved them and the user may have amended one since. Read them here only on a direct invocation.

**Every one of these may be empty, and empty means "this machine does not have that".** An empty `review_bots` does not mean there is no review — it means you cannot identify the reviewer by name, so treat every unresolved thread that is not from an `operational_bots` account as real feedback. An empty `iac_bot` disables the apply gate entirely. An empty `review_job` means you cannot re-trigger a review and must say so rather than retrying something that does not exist.

Use `$(~/.claude/scripts/skill-env.sh get api_script)` for the helper path throughout. Run it with `help` before calling a subcommand — that prints every subcommand with the arguments it takes, generated from the script's own source, which is cheaper and more reliable than reading the script. **Do not assume a subcommand exists on both forges**, because the two helpers are not symmetric and the GitHub one is thinner.

## Step 0b: Work out how this change reaches production

Merging is not shipping, and the gap between the two is where an unattended run goes quietly wrong: the merge succeeds, the run reports success, and the change is sitting in a pipeline that went red twenty minutes later with nobody watching. So **before** the merge gate, not after it, work out what happens when this lands and what would prove it worked.

Do this **contextually, from the repository in front of you.** There is no list to match against here on purpose: repositories differ, the same repository changes, and a baked-in expectation is worse than none because it keeps passing after it has gone stale. You are establishing three things, and the third is the one that gets skipped.

1. **The trigger** — what fires when a commit lands on the default branch. The repo's own CI configuration is the first place to look, and the question is narrower than "what CI exists": *which jobs run on a push to the default branch*, as opposed to on a tag, on a schedule, or on a manual dispatch. A repo whose deploy runs on a tag does not deploy when you merge, and reporting that it did would be a lie with a green tick next to it.
2. **The target** — what the trigger actually changes. A job called `deploy` might roll a container workload, hand off to a GitOps controller, apply infrastructure, publish a package, upload a static build, or print a plan and stop. Read the job, not its name.
3. **The observable signal** — the thing you could point at afterwards and say *that proves the new code is running*. This decides whether verification is possible at all, and it has to be specific enough to check: a workload's running revision, a published version, a URL serving the new build, an apply marker. "The pipeline is green" is a signal about the pipeline, not about the deploy.

Then establish two facts about your own position, because both change what you are allowed to claim later:

- **Can this session observe that signal at all?** Credentials, a cluster context, a VPN, a registry token — any of them may be missing. Probe it now, read-only, rather than finding out after the merge. A session that cannot reach the deploy target can still merge; it just cannot afterwards say the deploy worked. Probe **every** tool the signal needs, not the first one: one expired credential often disables several commands at once, and a session that proves `gcloud` is dead still learns nothing about `kubectl` until it tries it. Probing one and assuming the rest pushes the discovery into Step 10b, which is exactly where it is too late to pick a different signal.
- **How long does it normally take?** Read that off the repository's own recent successful default-branch runs rather than inventing it. That number becomes the verification budget in Step 10b, and a budget guessed from nothing is either a false alarm or a watch that never ends.

Record all of it with the run state, and **say it in one line before the merge gate**:

> `On merge: deploy job on the default branch rolls the api workload; observable via the cluster, ~6 min typical.`

**"Nothing deploys" is a complete and common answer.** Libraries, config repos, dotfiles and most internal tooling do not deploy on merge. Record it, say it, and skip Step 10b — a run that invents a deploy to verify will eventually report a failure for something that was never meant to happen.

**"Nothing deploys on merge" is not the same as "nothing left to do."** Plenty of changes reach their target through a command somebody runs afterwards — a bootstrap or setup script, an `scp` and a remote install, a `make deploy`, a config pushed to a box. That is still the deploy, and **Step 10c runs it**. So when the trigger question answers "nothing", ask the follow-up before moving on: *is there a command that makes this change take effect, and can this session run it?* Record the command and whether this session can reach the target, exactly as you recorded the rest.

**Never carry an expectation you did not derive here.** If the deploy path is genuinely unreadable from the repository — a pipeline shelling out to an opaque internal script, a controller configured somewhere else entirely — then *that* is the finding. Record it as unknown and let Step 10b report the change as merged-but-unverified, rather than manufacturing a check that passes for the wrong reason.

On a `--merge false` run this line is still worth producing, and it is arguably worth more: it tells the user what pressing the button is going to set off.

## Step 0c: Know the Budget, and Plan to Pause

A run of this skill can outlive a 5-hour quota window. Running out mid-flight is not a graceful stop: swarms, watchers and in-flight subagents are left wherever they were, and nothing records what the run was doing. So the budget is something to watch, and pausing is a step this skill performs on purpose rather than something that happens to it.

### Reading the quota — never call the API

The `claude-usage` extension already maintains a shared cache, and `/api/oauth/usage` is rate-limited **per account** with the Claude Code CLI itself polling it from every open session. Adding another caller is how a run gets itself throttled.

```bash
cat "${CLAUDE_USAGE_CACHE_DIR:-$HOME/Library/Caches/claude-usage}/usage.json"
```

On Linux the default is `${XDG_CACHE_HOME:-$HOME/.cache}/claude-usage/usage.json`.

- `snapshot.meters[]`, each `{id, percent, severity, resetsAt}`. `percent` is quota **used**, 0–100. `resetsAt` is absolute epoch **milliseconds**.
- Meter ids seen so far: `session`, `weekly`, `scoped:<Model>`, `spend`. **Read that as a sample and never as the set** — the extension emits whatever meters the account's plan exposes, so the ids present differ between plans and this list is the one place a reader is tempted to treat as exhaustive. Every meter also carries a **`group`**, which is what the pause decision keys on; see below.
- Writes are atomic, so a read needs no lock. **Never take `usage.lock`** — holding it makes every open editor window skip its own refresh, and a dead holder stalls them for a minute. **Never write into that directory**, either: a file-watch there fires in every window.
- **Freshness is `snapshot.fetchedAt`**, falling back to the top-level `updatedAt` when the snapshot carries none. That is the value the extension's own freshness chip shows, so it is the one to quote.
- The top-level `updatedAt` is when the file was last **written**, which is a different question. The extension pairs it with `intervalMs` to decide whether to refetch, and a refresh that *failed* rewrites the file with the previous snapshot still attached — so `updatedAt` can be newer than the numbers beside it. Never read it as the age of the numbers.
- Cadence is the file's own `intervalMs`. Read it rather than assuming a value — it is a setting, not a constant.
- `retryUntil` in the future means the account is already rate-limited — do not fetch.
- Only if the cache is missing or badly stale, fetch **once**: read the token from the macOS keychain service `Claude Code-credentials`, else `~/.claude/.credentials.json` → `claudeAiOauth.accessToken`, and `GET https://api.anthropic.com/api/oauth/usage` with `Authorization: Bearer <token>`, `anthropic-beta: oauth-2025-04-20`, `Accept: application/json`. Never write the result into the cache directory.

**Read the tightest *window* meter the file carries, and derive which one that is rather than naming it.** A window meter is one whose `group` is `session` or `weekly` — the windows that refill — and the gate takes the highest `percent` among those present, since that is the one that runs out first. `scoped:*` and `spend` are **not** window meters and are never the gate: a `scoped:<Model>` meter at 100% is why your agents are suddenly failing while the window reads healthy, which is worth knowing when something breaks and is not a number to police. Never turn one of those two into a reason to stop, and never into a question.

**Key on `group`, never on a list of ids, because the ids differ between plans and the written-down list was wrong.** Step 0c read `session` by name for most of this skill's life, and six separate runs filed the same defect: **this account's cache carries no `session` meter at all.** Measured seven times across one day, and then settled at the source rather than inferred from the cache — `/api/oauth/usage` returns a `limits` array holding exactly `weekly_all` and `weekly_scoped`, with no `session` kind in it and the legacy `five_hour` field `null`. So the absence was upstream rather than a stale file or a dropped mapping, and a gate keyed on the id found nothing to read, could not satisfy *90% or more*, and silently took the carry-on row on every check of every run. **It was not permanent, and that is the argument for deriving rather than naming**: four days later the same cache carried `session` and `weekly` and had dropped `scoped:Fable` and `spend`, so an id-keyed gate would have been dead one week and alive the next with nothing recording the difference. Keying on `group` reads whichever window exists, and on a cache carrying two it reads the tighter.

**When the file carries no window meter at all, say so in one line and carry on ungated.** Name the ids that *are* present — `no window meter in the cache (scoped:Fable, spend); no budget gate on this turn` — and say it once rather than at every boundary afterwards. This is the one reading with no action attached, and the line is the whole of its value: an absent meter degrades to *below the floor*, which is indistinguishable from a comfortable budget, so without the line a run that was never protected looks exactly like one that never needed to be. Never read the absence as a healthy value, and never invent a gate out of `scoped:*` or `spend` to fill the hole — `spend` in particular carries no limit to be a percentage of on a plan with uncapped usage credits, so its `percent` reads `0` however much has been spent.

**Two things about that example and that line, each a way the reading goes wrong.** The ids in it carry **no window group**, which is what makes it an example of this row at all — an illustration naming `weekly` would be a cache that must take the *pause* row, since `weekly`'s group is `weekly`, and a run matching its own three ids against it would stop gating on the one account where the gate is most needed. And **the reading is still re-taken at every step boundary**, exactly as the rows above it are: this row describes a reading rather than a latch, so a window meter that appears in a later read gates normally from then on. An empty or badly stale cache satisfies this row too — `retryUntil` in the future forbids the one-shot fetch, and a snapshot whose only meter is `spend` is representable — and both of those repair themselves on the next refresh, which a run that had stopped reading would never see.

**Name the meter with every percentage you quote.** `62%` is not a reading; `weekly 62%` is. The extension's status bar draws one chip per meter, so an unlabelled number is one nobody can check against it — including you, a step later.

**This is the same file the Claude Usage extension displays**, so if your number disagrees with the extension's, check you are comparing the same meter and then assume the bug is in how you are reading the file.

### When to pause

Check at **step boundaries** — it is a local file read, so it is cheap enough to do often, and a step boundary is where pausing is safe anyway.

| Reading | Action |
|---|---|
| The tightest window meter at **90% used or more** | Pause. Invoke the `pause` skill. |
| The tightest window meter below 90% | Carry on. Nothing else in the file is a pause trigger. |
| **No window meter present at all** | Say so in one line, naming the ids that are, and carry on. There is no gate on this run. |
| Below the floor, parked on a watcher | Do nothing. A parked run spends nothing; wall-clock is not the thing being budgeted. |

**90% is a floor, not a suggestion, and "I am nearly finished" does not raise it.** The pause itself costs tokens — stopping watchers, flushing state, writing the file, sending the ping — so the threshold exists to leave enough window to perform it. A run that pushes past the floor because the merge is two minutes away is the run that cannot pause cleanly when those two minutes turn out to be twenty. **The margin is sized to afford the pause, never to stay clear of the limit.** It was 15% of the window and is now 10%: with usage credits enabled an overrun is absorbed rather than fatal, so the only thing the floor still has to buy is the time to stop the watchers and write the state file. Move it deliberately if that stops being true, and never restore 85 as though it were a typo.

**A window meter is the only thing this decision reads. `scoped:*` and `spend` are not the run's business at all.** Do not weigh them, do not pause on them, do not mention them as a reason to stop, and above all **never raise a question whose subject is a quota reading, whichever meter it came from** — a run that stops to consult the user about the budget has invented a gate out of a number it was not asked to police. **The one carve-out is *At a gate you are already stopped at* below**, which adds a budget line to a question the run was going to ask anyway; that is a precondition rather than permission, and it is the only route by which a reading reaches the user at all. Observed exactly that way: a run read `weekly 85%`, decided a review swarm was too expensive to launch without consent, and stalled with an approved change request one step from the merge while the user was mid-task. **That prohibition is unchanged in force and it was never about which meter.** What it forbids is asking, and downgrading work a flag already named because a reading looks expensive — Rule 7 owns the second half. The table above is this skill's own decision and its only two actions are *pause* and *carry on*, neither of which is a question. So reading the weekly window as the gate where no session window exists is not the failure that paragraph records; putting a reading to the user is, whichever meter it came from.

**The floor exists because the pause itself must stay affordable**, and that reasoning is window-agnostic: stopping the watchers and writing the state file costs the same whichever window is running out, and 10% of a weekly window comfortably covers it. If a limit genuinely runs out past the floor, the platform stops the run and that is the signal — pre-empting it beyond the floor is not this skill's job.

**A `weekly`-group pause pings and stops; it never arms a return.** `pause` arms an automatic return only against a `session`-group window, because that one refills in hours. A weekly window can be six days from its reset — measured on this plan — so an armed return there is not a pause but an abandonment with a timer on it, and whether to park work that long is the user's call rather than this skill's. Say which window the pause was taken on, so the ping says whether anything is coming back. See that skill.

**A pause leaves the merge queue, and this gate is what made that reachable.** While the gate read a meter this account does not have it never fired, so no budget pause ever happened and a parked run holding the mutex cost nothing. Now a run inside *Serialize the merge* can pause on `weekly`, and that sequence holds the mutex across the base check, the merge, the push and a whole pipeline. **`pause` Step 2 owns the release**, before the state file is written and guarded on `merge_claim_label` being set; do not restate the mechanism here, because a second copy of it is a second copy to get wrong.

### Journal as you go, so the pause is affordable

The usual moment to pause is the moment there is least budget to do it with, and a half-written state file reads as resumable while being useless. So do not compose it from scratch at the end. **Append to the pause state at every step boundary** — one small write, exactly as the decision ledger is already appended to as decisions happen. Three fields are enough to keep current:

- the step and round you are in,
- `next_action` — the single next thing to do, as an instruction,
- the decision ledger text,
- the run checklist's items, url and update hash. The hash is what keeps the link stable across a pause: without it a resumed run has no way to update the page the user is holding, and publishes a second one.

Everything else is read from the forge or from `git` at pause time, which is affordable. Prose is not. A run that journals as it goes pauses with one atomic write.

### At a gate you are already stopped at, fold the budget into it

**This never creates a gate.** It applies only when the run is *already* blocked on an `AskUserQuestion` it raised for one of the reasons in **Asking mid-run** — then, and only then, the budget rides along on a question that was going to be asked anyway. Read the heading as a precondition, not as permission: a question whose subject is the quota is the thing this section forbids, and raising one *in order* to reach this paragraph is the misreading it exists to close.

Why the exception is worth having at all: a blocked question spends nothing while it waits, so the threshold cannot be crossed during the wait, and the real risk is that the answer arrives after the window has gone. At that moment the user is demonstrably at the keyboard, which is the only time the follow-up is free — so add one line to the question already on screen saying the window is nearly out, and let them say whether to park it.

With no such gate open, there is no question. Apply Step 0c's table and move: pause if it says pause, carry on if it does not.

**Never pause with an unanswered question dangling.** The question exists only in the transcript, and a paused session swallows the answer the user is in the middle of giving.

## Step 0d: Arm the Notifications — before the first unattended step

**Engaging autopilot is the gesture that says the user is walking away, so nothing may reach Step 1 with their phone unarmed.** Usually it is already armed when this step runs — a fix skill arms at its own Step 0 — and this step's job is then to confirm that rather than to send again. Where it is not armed, this step is the last place it can be.

Notifications are **opt-in per session** and the opt-in is a sent ping: `notify.py` writes `armed_at` only on a successful send, and until then it logs `skip: session not armed` and stays silent however long the turn runs or however stuck the run gets. So an autopilot run that only pings at Step 11 arms the session *after the run is over*, which is the one moment the arming is worth nothing. Everything in between — a permission prompt, an `AskUserQuestion`, a failure — happens into a session that cannot speak.

**So send one ping here, before Step 1**, via the `ping` skill with the `Skill` tool. Level `progress`: the work is starting and continues. The body says what is being taken over and where the run will stop, because that is the thing the user wants to confirm as they leave:

> `Taking PLAT-3276 from here: open the MR, work the review, stop before the merge. Nothing needed unless I get stuck.`

That single send does both jobs — it tells them the hand-off happened, and it arms the session for every automatic notification that follows.

**It is also what makes asking possible at all.** An `AskUserQuestion` raised later in the run notifies the phone only because the hook is armed here — `notify.py` is registered on `PreToolUse` for `AskUserQuestion`. Unarmed, the run stalls on a question nothing ever told the user about, which is the worst of both behaviours.

**Skip it when the session is already armed.** Read `~/.claude/notify-state/sessions/<session-id>.json`; an `armed_at` already present means the user has pinged this session before and the automatic notifications are live. Say so in one line and move on rather than sending a second announcement.

**On a hand-off that skip is the normal case, not an exception.** Both fix skills arm at their own Step 0, on every run, because their gates — the plan approval above all — sit in front of this skill and are the ones a user actually walks away from. So the session reaching here from a hand-off is already armed, and this step's job there is to confirm that in one line and move on. Sending anyway would hand the user two announcements for one run, minutes apart, saying the same thing. What this step still exists for is the two routes with no fix-skill Step 0 behind them: a **direct** invocation and a **mid-run amendment**.

**Never arm when `--autopilot false`**, which is a rule about *this* skill and not about the run. There is no unattended tail here to notify about. It is not a reason for a fix skill to withhold its own Step 0 ping on an `--autopilot false` run: that run still has a plan gate, so it still arms, and both fix skills say so explicitly.

**When a merge request for this branch is already open, this ping carries its URL.** That is the resumed and amended routes below: `/autopilot --merge` landing on work that is already pushed, or a run picking up the merge request an interrupted one left behind. Read it before composing the body — the forge helper's branch lookup answers it — and put the URL in the body, which discharges Step 4b's link ping as well. One that does not exist yet gets no placeholder and no promise; Step 4b sends the link the moment there is one.

**A failed send never fails the run.** A missing or unconfigured `~/.claude/notify.json` makes the ping a no-op, and the `ping` skill deliberately does not write `armed_at` on a failed send. Report what it said in one line and carry on — the work is not contingent on the notification.

**Then tick item 1 on the run checklist**, with the outcome rather than the intention: `done` on a send, `skipped` with the reason on a failure or an already-armed session. Arming is item 1 precisely because it is the obligation this skill has demonstrably skipped while carrying the instruction twice, and an item ticked `done` on a send that never landed is worse than no item at all.

### Every route arrives armed, and two of them arm here

All three ways into this skill mean the same thing, so the session is armed on all three before Step 1 — what differs is which skill sent the ping:

- **By hand-off** from a fix skill — **already armed**, at that skill's Step 0. Confirm it and move on; do not announce the run twice.
- **Directly** (`/autopilot <ticket>`) — arm here, before Step 1. Nothing has run ahead of this step, so there is no earlier ping.
- **As a mid-run amendment** (`/autopilot --merge` on work that was never a fix-skill run) — **arm at the moment the amendment lands.** This is the route that most needs it and the easiest to miss: the run is already in flight, Step 0d is behind it, and the user has just said *take it from here* in the clearest possible terms. Check `armed_at` and send the opening ping if it is absent, before acting on the flags.

## Step 1: Implement — direct invocations only

**Skip this step entirely when you were reached by hand-off.** A fix skill that invokes this skill has already done everything in it, and invoking one back would restart the work that just finished. Go to Step 2.

On a direct invocation, invoke `fix-linear` (ticket id) or `fix-freeform` (anything else) with the `Skill` tool, forwarding every flag from the invocation. That skill resolves the defaults, sets up the branch, plans, implements, produces the commit message and the description, and hands the run back here. You do not re-do any of it.

**Its interactive gates stay open, and that is deliberate.** This is the part of the old behaviour that changed: autopilot no longer self-resolves the fix skill's questions. The automation starts after the code is written, so a vague ticket gets a question, an ambiguous requirement gets `AskUserQuestion`, and the plan gets shown — because the user who typed `/autopilot` is, at that moment, still at the keyboard. What they asked not to be interrupted for is the pipeline, the review and the merge, which is hours of waiting they should not have to sit through. Suppressing the questions as well would buy nothing and cost a whole implementation when a reading was wrong.

Two things hold on every route:

- **Start the decision ledger, and append to it as you go.** Every call nobody reviewed gets one line in the scratchpad ledger at the moment you make it, the locked plan's own judgment calls included. Nothing is published to the forge here, because there is no change request yet; the ledger stays local until Step 4b, which puts whatever it holds into the description as the request opens. See **The decision record**.
- **The no-comments rule still applies.** The code carries no explanatory comments, no banners, no docstrings that were not already there, no TODOs, no ticket references. The fix skills restate this in full; do not let an unattended run be the reason it slips.

**Every flag but `--merge` and `--max-rounds` belongs to the fix skill.** `--branch`, `--quick-description`, `--diagram` and `--review` are resolved there, against this machine's defaults, and this skill does not second-guess any of them. In particular, an unattended run is not grounds to turn a swarm on that the machine's default left off, nor to spend the full description panel where it left the inline write.

**The swarm and the diagram are this skill's to run, and that is about *where*, not whether.** The fix skill deliberately does not run either on an autopilot run. `review-code` fires at **Step 5b**, in the turn that arms the watcher, because the branch is pushed by then and `fix-feedback` needs a merge request to anchor each confirmed finding to — fired before the push, those findings would have nowhere to land. `changes-diagram` runs at **Step 8b**, once the review is settled and before the merge: the code has stopped moving by then, and the branch and the worktree it derives its base from both still exist. On a `--branch default` run neither reasoning survives, because there is never going to be a merge request: the fix skill runs its own diagram and its own swarm there, and Steps 5b and 8b are skipped.

## Step 2: Commit

Register the run's paths first, as the next paragraph says, because `commit-msg` reads the index. Then invoke `commit-msg` with the `Skill` tool and commit with the message it produces. One commit for the implementation.

**Register by name, then refresh immediately before the commit.** `git add -A` and `git add .` are forbidden, and so are `git add -u`, `git commit -a`, their long forms, and `git add -- .` — a blanket pathspec after the separator is the same sweep wearing the explicit form's clothes. Register the paths this run changed, and nothing else, as soon as the implementer reports them — before `commit-msg`, which reads the index:

```bash
git add -- <every path this run changed>
```

**The index is the run's record of its paths, and the content it holds goes stale.** Register a path changed after that right after the edit, never before it — a fact-check finding fixed in the file rather than cut from the text, or a fix made before the commit. Measured, `git add` on a path still equal to `HEAD` records nothing, so the refresh skipped the edit that followed. Take the paths from the implementer's report and your own edits, never from `git status`: that read names an agent's stray file too, and a list built from it stages the stray by name. The index survives a compacted context where your memory of the edits does not. Then refresh every registered path immediately before the commit:

```bash
git update-index --remove --again
```

It re-stages each path whose index entry differs from `HEAD` with that path's current content, drops a registered file deleted since, and touches nothing else. **The flag order is load-bearing**: measured, `--again --remove` refreshed nothing and exited `0`. So did the right order run from a subdirectory, because it refreshes only the paths under the working directory: run it from the repository root. The refresh needs an index equal to `HEAD` when the run starts editing, which the clean tree read before the first edit guarantees, and every commit consumes it. An empty index here means nothing registered the run's paths, so register them now from the same two sources.

**The forbidden shapes fail in opposite directions, which is why all four are named.** A run refused one reaches for the other. Measured in a planted repository whose tree held a modified tracked file, a new file the run had created, and an agent's stray `CLAUDE.md.entries`: `git add -A` staged **all three**, so whatever is sitting in the tree gets committed — and a subagent's working file is sitting in the tree, which an emphatic read-only prompt has twice out of twice failed to prevent. `git add .` is that same sweep scoped to the working directory, which from the repository root is the same thing. `git add -u` staged the modified file alone and **silently dropped the new file the run had created**, so the change ships incomplete and nothing says so; `git commit -a` applies that same rule at commit time. The explicit path list was the only one of the three forms measured that staged exactly the run's own paths, and it is the policy because it removes the mechanism rather than detecting it. **It bounds paths and not content**, which is the one thing it cannot do and the reason that wording is exact: an agent line appended to a file this run also changed is staged along with the run's own edit to it, and the read below reports nothing, so neither half of this control sees a stray write that lands inside a path already on the list. **Immediately before** carries as much of this as the paths do: an index staged earlier does not hold an edit made since. A fact-check correction was once left unstaged that way, and it surfaced only because a later base merge refused the dirty tree.

**Then read the tree after the commit, against the paths the commit touched.**

```bash
git status --porcelain --untracked-files=all
```

```bash
git show --name-only --format= HEAD
```

**A path in both lists, with any status but `??`, stops the run before the push.** The commit carries that path and left part of its content behind, which is the exact shape of an edit made after staging. Read `git diff -- <path>` first. When the change is this run's own, register it, then ask whether the commit is already on a remote:

```bash
git add -- <path>
```

```bash
git branch -r --contains HEAD
```

No output means the commit is on no remote, so amend it:

```bash
git commit --amend --no-edit
```

Any output means the commit is pushed, and a pushed commit is never amended. Make a follow-up commit instead, with a message from `commit-msg`:

```bash
git commit -m "<follow-up message>"
```

The signing rule below applies to both. Then read the tree again. When you cannot attribute the change to this run, leave it out of the commit and ask: `AskUserQuestion` naming the path and its diff, with a `question` ping. Folding in a stray and dropping a correction both ship something wrong, so the choice is the user's.

**Every other path it names is reported, and none is a thing to stage.** Report a tracked path outside this commit on a line of its own. The user's own uncommitted work stays exactly where it is — on this repository a symlinked editor settings file is dirty on an ordinary run, and it was never this run's to commit. Anything else is a path this run did not create: report it, with its contents when it is small, and never fold it into a commit. **This read is the half that works when an agent ignores its prompt**, which is the measured case rather than the hypothetical one, and `--untracked-files=all` is what makes it a report rather than a bare signal — it names each file inside a stray directory where the default collapses them to the directory's own name. Its three blind spots are written down so nobody has to rediscover them. A path an ignore rule hides is invisible to this read, and invisible to every staging command too, so it cannot reach a commit either. A stray write appended to a path this run changed is invisible in the other direction — the refresh stages it with that path and this read prints nothing — so read the diff of what you staged when an agent has touched the tree, because no tree read afterwards can recover it. And a forgotten registration reads exactly like a stray: the run's own path is reported rather than committed, which is louder than a silent omission and still not mechanical.

**Commit under the repository's own configuration, and never disable signing.** `git -c commit.gpgsign=false commit …` is forbidden, and so is `--no-gpg-sign`, overriding `gpg.format`, writing the repository's own config, and every other route to the same place. A run invented that flag at runtime with nothing asking for it, used it twice, recorded neither use, and gained nothing by it because signing was working on that machine. This is the *written down versus invented at runtime* line arriving on a security setting: a run that believes signing has to come off says so and asks, and never decides it alone.

**A signing failure is a credential problem, so it goes to The re-auth gate and never to a switch.** Name the key that failed and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask. Committing unsigned instead is the exact move that gate exists against — switching a check off, and then reporting the work as done.

**`error: cannot run gpg: No such file or directory` is a red herring, and it is the one that caused this.** Measured rather than reasoned, four ways. Under `gpg.format=ssh` a commit is signed by `ssh-keygen` and `gpg` is never asked to make a signature. A good signature verifies with no error at all. A genuinely *unsigned* commit prints no error either — just `N`. What produces that message is git trying to **verify** a commit carrying a **PGP** signature with no `gpg` installed, which is every commit on a default branch whose merges the forge authored and signed with its own key. So `%G?` reading `N` beside the error means *could not verify* rather than *unsigned*, and neither of them says anything about whether this machine's signing works. The run that invented the flag read that error twice and concluded first that signing was broken and then that `gpg` needed installing; both were wrong. Settle it the one way that answers the question — make a commit and read `git log -1 --format='%G? %GS'`, where `G` and a signer identity mean signing works.

## Step 3: Describe

**On a hand-off the description already exists** — the fix skill produced it before handing over. Use it as it stands; do not regenerate it, and do not run a second panel over the same diff. Regenerate only on an explicit `--quick-description false` amendment (see **Amending a run in flight**).

On a direct invocation the fix skill you called in Step 1 produced it, the same way. If for any reason there is no description in hand, invoke `changes-description` with the `Skill` tool, passing `--inline` when `--quick-description` is true — it then writes the description in that same turn, with no workflow, no run ID and no yielded turn — and no flag at all when it is false.

**The description must come from `changes-description`.** If you are composing prose for a description field yourself, you have skipped a required step — invoke it with `--inline` at the very least, which keeps your prose and adds back the two things a lone writer has evidence of getting wrong: the mechanical word budget, and the fact-check against the diff. That skill's own Rule 5 already forbids freehand, and a rule kept only inside the skill that gets skipped is invisible to the one reader who needs it.

**"In hand" means an artefact that skill produced** — identified by its workflow run id, or by the `--inline` fact-check it ran against this diff. Prose sitting in this context window is not a description in hand, however carefully it was written and however much of the diff went into it. That undefined phrase was the whole of the gap: *"if for any reason there is no description in hand"* permitted reading the diff, writing a wall of text, and calling it in hand. Two descriptions were produced that way at about 1,100 words each, eleven sections and tables apiece, and the panel cut one of them to 284 words and found a rollout fact stated backwards.

**On a `--branch default` run there is no description field to fill**, so the text is the change summary that goes into the Step 11 report and, where it is short enough to belong there, the commit body. Everything below still governs it: a summary nobody will read on a merge request is not licence to write it carelessly, because it is the only account of the change a reader will ever get.

**Nothing in the description says how it was produced.** No authorship line, no "written autonomously", no robot emoji, no note that a debate or a fact-check ran, and no count of rounds. A human opens a MR with finite attention, and every line that is not about the change competes with the lines that are. How the text was generated is a fact about the process, not about the change.

Announcing that an agent wrote it is worse than merely useless. It invites the reader to discount everything above it, and it reads as a disclaimer rather than as engineering. The work stands or falls on whether the description is accurate and the diff is right.

**The run's provenance goes to the user in your own reply instead** — rounds, unanimity, fact-check status, outstanding objections, anything you overrode. That is where it is actionable. If the fact-check did not complete, tell the **user**, clearly: it is a reason for them to read the description harder, not a caveat to print on the MR.

## Step 4: Push and Open the Merge Request

**This is the point where this skill supersedes `fix-linear`'s and `fix-freeform`'s Important Rule 1**, which forbids pushing and creating merge requests. That rule exists so an interactive session never surprises the user with external state. An autonomous run was explicitly asked for exactly this, so the prohibition is lifted **for the branch this run worked on and for nothing else**. You still never force-push, never touch another branch, never amend a commit that is already on the remote, and never act on a merge request this run did not open.

### The flag checkpoint — before the push, not after

Re-read the flags Step 0 resolved and assert, one at a time, that every flag which resolved **true** has produced the artefact it names. **Opening a merge request without the artefact each true flag names is a failed run, not an incomplete one.** State it to yourself that way, because every softer framing — a reminder, a nice-to-have, something to catch up on later — is what the failure looked like from inside: the flags were announced correctly in the run's first message and then never consulted again, two descriptions were written by hand, `review-code` was never launched at all, and the user found out two merge requests in.

| Flag, resolved true | The artefact it names | Due by |
|---|---|---|
| `--quick-description true` | a description `changes-description` wrote under `--inline`, carrying its measured word count and its fact-check against the diff | Step 3 |
| `--quick-description false` | a description from a `changes-description` workflow, named by its `wf_…` run id | Step 3 |
| `--review true` | a `review-code` run id, and its confirmed findings entering the Step 6 loop | Step 5b — or **already**, on `--branch default` |
| `--diagram true` | a published page url appended to this merge request's description | Step 8b — or **already**, on `--branch default` |

**Two of those fall due after this step, and that is what the third column is for rather than a hole in it.** `review-code` runs at Step 5b because `fix-feedback` needs a merge request to anchor each finding to, and `changes-diagram` runs at Step 8b because the code has to have stopped moving first. So what is **asserted** here is every artefact already due — the description, on every run — and what is **recorded** here is every artefact still owed, against the step that owes it. A checkpoint demanding all four before the push would fail on every correct run, and a check everybody learns to read past is worse than no check.

**On a `--branch default` run both of those are already due instead**, and that is the one path where this checkpoint does the most work. Steps 5b and 8b are skipped there — Step 1 says so — because there is never going to be a merge request, so the fix skill ran its own swarm and its own diagram before the hand-off. That path therefore has nothing to record as owed and everything to assert, which is the right way round: it is the only path with no review at all between this change and the branch every other checkout is cut from.

An owed artefact must be an **open item on the run checklist**, which is what carries the promise past a compacted context window: the `Stop` gate holds the first turn end at which **nothing is in flight and items remain open**. Know that bound exactly rather than approximately, because it is narrower than it sounds: `standing()` reads an in-flight item as healthy whenever its `waiting_on` names nothing checkable, so a turn ending with the pipeline watcher armed and `review` never launched is **not** held, and the watcher's per-poll `reconcile` rewrites `stops` to `0`, so the three-stale-turn-ends path cannot accumulate behind it either. The one handle that *is* checkable is a workflow id: an item whose `waiting_on` reads `workflow <wf id>` and whose state file exists has lost its waker, so the `Stop` hook holds on it at every turn end — **even beside an item that is genuinely still in flight**, because the two answer different questions. A live sibling settles *will anything wake this run*; it says nothing about whether this obligation was dropped, and treating it as proof of health is how a dead swarm hid behind the pipeline item ticked next to it. The hold says nothing about an item waiting on a `Monitor`, which nothing can observe, nothing about prose that merely mentions a finished run, and nothing about an item that was never put in flight at all. What the gate does catch is the moment the obligation is genuinely abandoned — the watcher ticks its own items `done`, nothing is left in flight, and an owed artefact is still open. `review` is also one of the items `reconcile` deliberately leaves manual — there is no generic signal for *a swarm ran and its findings were worked* — so nothing is going to tick it on your behalf. A `skipped` tick against a flag the user set true is the defect this table exists to catch, and clearing it needs the user's word rather than yours; see Rule 7.

Say the result in one line before pushing — *"description: inline, self fact-checked · review: owed at 5b · diagram: off"*. **`self fact-checked`, never `fact-checked`**, on the `--inline` path: `changes-description` draws that distinction deliberately, and a checkpoint whose whole purpose is stopping a flag's promise from being faked is the last place to write the stronger word. A due artefact that does not exist is not a thing to note and continue past. Go and produce it, then come back here.

**The tree is part of this checkpoint, because Step 3 can write a description after the Step 2 commit.** A fact-check finding fixed in a file there is in no commit at all. Read the tree against every path this branch commits:

```bash
git status --porcelain --untracked-files=all
```

```bash
git diff --name-only "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"...HEAD
```

A path in both lists, with any status but `??`, goes back to Step 2 and its stop before anything is pushed. The three-dot form diffs from the merge base, so it names every path the branch commits. On a branch with no pushed commits of its own, those are exactly the paths the unpushed commits touch. A feature branch that is already pushed also lists the paths of its pushed commits, and Step 2's stop makes a follow-up commit there instead of an amend.

### 4a. `--branch default` — push, then verify, then the run is over

The fix skill committed onto the default branch and no merge request is coming. Push that branch, **verify the deploy per Step 10b**, report per Step 11, and stop. The deploy matters more here than anywhere else in this skill: nobody reviewed this change and it is already on the branch every other checkout is cut from, so whether it actually came up is the only safety net left. Steps 5 through 10 are about driving a merge request to merge; with none in existence there is nothing for them to watch, review, approve or merge, and inventing a branch at this point to give them something to do would be making the user's decision over again at the last possible moment.

**Fast-forward only, and never force.** Someone else may have pushed since the fix skill cut its base. `git pull --ff-only` and push again; if that fails the history has diverged and this run no longer knows what it would be writing on top of — stop and report it per Step 11's stop conditions. Do not merge, do not rebase, do not force.

**Say plainly in the report that the change is on the default branch and was not reviewed by anybody.** That is the trade `--branch default` makes, and it is the user's to make, but it is the one fact they need back from a run they were not watching. If `--review` was on and `fix-freeform`'s Step 5e produced findings, those findings now describe code that is already live — lead with them.

### 4b. Everything else — open the merge request

Push the branch, then open the MR with the helper's create command. Description from Step 3. Where there is one ticket the title is `TICKET_ID: <commit subject>`; where the change closes several it carries each of their identifiers, per the multi-ticket paragraphs below; with no ticket it is the commit subject alone.

**The identifier in the title is what links the merge request to the ticket.** The forge integration matches it literally — in the merge request title and in the branch name — and on a match it attaches the merge request to the ticket and moves the ticket's state as the merge request opens, enters review and merges. `BRANCH_NAME` already carries the identifier, so the branch alone is usually enough; putting it in the title too costs nothing and stops the link depending on which of the two matchers fires. A paraphrase or an abbreviation matches neither, and it fails in the direction that matters: the merge request looks entirely normal, and the ticket sits in its pre-review state with the work already merged.

**A change request may cover several tickets, and a title naming one links only that one.** The title carries the identifier this run was named for and `BRANCH_NAME` carries the same one, so both matchers point at the same ticket and every ticket beyond it is linked by nothing. It fails in the direction the paragraph above already names: the merge request looks entirely normal, and the second ticket sits in its pre-review state with the work already merged. **This is a workflow the repository prescribes rather than an accident** — two tickets editing one asserted slice should land as one change, because two change requests over that span mean a guaranteed conflict and two rounds of assertions against the same file. So it recurs, and it is invisible when it does.

**What the integration matches for several tickets was measured here on 29 November 2026, and the measurement is why this step takes the shape it does.** One probe change request carried two bare identifiers in its title and four more in its description, each in a different shape so each could be read on its own, on a branch deliberately named with **no** identifier so the branch matcher could not answer for the title. It was closed unmerged and every throwaway ticket canceled. What it found:

| Shape | Attachment | State |
|---|---|---|
| a bare identifier in the **title**, first and second alike | yes | reaches the in-review state |
| a bare identifier alone on its own **description** line | yes | **never moves at all** |
| a **closing** word then identifiers, in the description | yes | reaches the in-review state |
| a **contributing** word then identifiers, in the description | yes | stops at the in-progress state |
| an identifier behind a bold label — `**Tickets:** TICKET_B` | **none** | never moves at all |

**So a bare multi-identifier title links every identifier in it, and this step uses it.** Both title identifiers were stamped at the same instant, which is what makes them one matcher pool rather than a first-wins rule. The worry this replaces was that a bare form might attach *without* moving state, on the documentation's *contributing rather than closing* sentence — and **the word-class control is what settles it**: `Part of` stopped at the in-progress state while `Fixes` and both bare title identifiers reached the in-review state, from one description edit, at one instant. The bare title sits with the closing word rather than with the contributing one.

So **the title carries every ticket this change closes**, bare and space-separated, with the subject after the last of them:

```
TICKET_A TICKET_B: <commit subject>
```

**Where that would make the subject unwieldy, a closing word in the description is the measured equivalent** — the same reading above, so this is a choice between two working forms rather than a fallback to an unverified one:

```markdown
Fixes TICKET_B, TICKET_C
```

**A ticket this change only moves along cannot go in the title at all**, because no title shape expresses *contributing* — a bare title identifier reaches the closing lifecycle, as measured. That one goes in the description behind a contributing word:

```markdown
Part of TICKET_C
```

The two word classes differ in whether the merge moves the ticket's state, so the choice is about what the change actually did rather than about phrasing. A magic word in a **comment** links nothing on either forge, so the title and the description are the only places any of this works.

**Never a bold label.** `**Tickets:** TICKET_B` is the shape a run already tried, and it is now measured to form **no attachment at all** — not a weaker link, none. A bare identifier on its own description line *does* attach, so the label is what broke it rather than the description, and the earlier record reading that failure as the description form linking nothing was wrong in a way worth correcting: it attaches and never moves state, which is a different defect with a different fix.

**What the probe could not reach.** It was closed rather than merged, so no shape here is measured through to a completed state: attachment and the open-time transition are measured, and **the merge-time transition is inferred** from the word-class control and from nothing else. Merging into a throwaway base branch was considered and not run, the completion transition commonly being configured for merges into the default branch alone — so a negative there would have been ambiguous between that restriction and the bare form, and an experiment whose negative teaches nothing does not earn a second change request. Step 11 is what covers the gap, on every run rather than once.

**Record every covered identifier in the items file as well**, comma-separated in the one `ticket` field, which is free text and needs no new field:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json --run ticket='TICKET_A, TICKET_B' --publish
```

That is the carrier rather than this context, for `plan_page`'s reason: the items file is the one piece of run state surviving both a compaction and a pause, and **Step 11 reads the covered list back out of it**. A run that knows it bundled two tickets and records it nowhere has recorded it nowhere.

**None of this is trusted to have worked.** The magic-word form is documentation rather than a measurement taken here, so Step 11 reads every covered ticket and attaches the merge request to the ones the integration missed. That is what makes shipping on the documented form safe: it is verified on every run that uses it rather than once.

**The user may land the change themselves while the run is still working.** It is not a conflict and not a race to recover from — a human merging is strictly stronger than the gate this skill was going to apply. Most often the run invited it — see Step 5b on never reporting a change request as ready while a review is still running. What it breaks is the assumption that the branch is still the place to put work: a squash merge rewrites the commit, so a later push onto that branch no longer shares history with the default branch, and the forge may have deleted the branch under you so the push silently recreates it. Observed exactly that way — a review round finished after the merge and pushed a fix onto a branch with no open merge request, where it would have sat unnoticed.

So before pushing anything at Step 6 or later, **re-read the merge request's state**. Found merged: do not push to the old branch, do not reopen anything. Cut a fresh branch from the updated default branch, cherry-pick only the commits that did not land, and open a second merge request for them. Say in the report who merged the first one and which commits the follow-up carries, because the user's mental model is that everything went in together.

**If a merge request for this branch is already open, this step is already done.** A previous run of this skill can be killed between Step 4b and Step 9 — a rate limit, a dropped session — leaving a pushed branch, an open MR, a written description and a green pipeline, none of which this run produced and all of which it owns. Resume from state rather than re-running the flow: read the MR's diff, description and checks, treat whatever they already contain as complete, and re-enter at Step 6. Do not open a second MR, do not regenerate a description that is already on the MR, and do not re-commit a change the diff already carries. Steps 1 through 4 are skipped in that case, and Rule 6's "this run owns exactly one branch" extends to the branch and MR the interrupted run left behind.

Open it as a normal merge request, not a draft — the review bot runs as a CI job regardless, and a draft cannot be merged or queued, so opening as a draft buys nothing and blocks Step 9.

**Put the plan page's link and the run checklist's link in the description now, not at Step 11.** A link that appears only once the run is over cannot be refreshed during the run, which is the whole point of publishing the checklist in the first place; and the plan is what a reviewer wants *before* reading the diff, not after the merge. Both go in as the change request is opened — two labelled lines near the top, and the label is the whole of each:

```markdown
**Plan:** <url>
**Run checklist:** <url>
```

The label earns its place, because a reader of the merge request who is not the user cannot tell what the link is without opening it. Nothing after the label earns anything: see Rule 17.

**Both URLs come out of the items file, never out of this context.** `plan_page` is the plan's, recorded by the fix skill in the same command that published the plan, and `change_request`/`url` hold the rest. Read both straight out of that file's `run` object — `run.plan_page` and `run.url` — which is JSON and needs no helper. **Never `run-checklist.py items` for this**: that subcommand takes a *rendered page* or a published url, and handed an items file it exits non-zero saying the file `carries no checklist block`, which reads like a malformed items file rather than the wrong argument. That is the whole reason they live there: the items file survives the hand-off and a pause, and a plan published before a compaction is otherwise a URL nothing can recover. **An empty `plan_page` writes no line and earns no remark** — the run reached this step without a published plan (the publish failed, or no store was reachable), which is an ordinary outcome the gate is already written to tolerate.

**Send the user the link, in this same batch.** The merge request is the one thing this run produces that the user might want to look at *before* it lands, and until this step existed nothing guaranteed they were ever told it was there. Step 0d's ping goes out before Step 1, so before there is anything to link; Step 11's goes out after the merge. In between, the only thing that could carry the link was the automatic turn-end notification — and that appends it **only when the turn's summary happens to name a merge request**. The summary is written by a model from a turn whose headline was *arming a pipeline watcher*, so on a quiet run the user was first handed the link once the change had already merged, which is the one moment it is no longer worth opening.

So invoke the `ping` skill with the `Skill` tool, level `progress` — the work continues. The body carries the URL, what the run does next, and **where it stops**, because under `--merge true` that is the user being told how long they have to look:

> `demeter opened a merge request` → *Opened the merge request for the notification fix; CI is running and it merges itself when green. Nothing needed.* plus the URL.

**It is owed even when Step 0d was skipped.** An `armed_at` that was already present means the user walked away earlier, not that anything has told them about this merge request.

**It is not owed when Step 0d's ping already carried the URL.** On a resumed or amended run the merge request can already be open before the opening ping goes out — Step 0d covers that case and its ping is then the delivery. Two notifications minutes apart carrying the same link is the noise this step is trying not to become.

Then tick both items and record the change request on the page, in this same batch:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json open=done link=done \
  'pipeline=in-flight:the pipeline on the change request' \
  --run change_request=<url> --publish
```

`link=done` records the send, not the intention. If the ping failed, correct it to `skipped` with what it printed, exactly as Step 0d does for the arming item.

**If the decision ledger already has entries, its fold goes in now too, in this same edit.** Step 1's own judgment calls are the usual reason it is not empty by the time the request opens, and this is the one point where publishing the record costs no extra round trip at all. An empty ledger writes nothing and earns no remark. **The decision record** owns the rule; what this step owes is noticing that the cheapest moment to discharge it has arrived. Where the fold goes in here, the item is discharged — `reconcile` sees it in the body on the watcher's next poll, so there is nothing extra to tick.

Later edits append to this same description — the diagram link at Step 8b, and the decision-record fold whenever the ledger grows — and all of them must leave these two lines where they are, with **the fold last of all**. **On a `--branch default` run there is no description**, so both links go into the Step 11 report and the ticket comment instead, exactly as the decision ledger already degrades there.

## Step 5: Arm the Watcher — never poll in-turn

**Steps 5 through 10 apply only to a run that opened a merge request.** A `--branch default` run ended at Step 4a — go to **Step 10b**, because pushing the default branch fires the same deploy a merge would, and then to Step 11.

You now need to know when the pipeline finishes and when the reviewer reports. **Use the `Monitor` tool.** Do not use `sleep` loops, do not call `TaskOutput` in a wait loop, and do not hold the turn open. A monitor runs in the background and wakes the session with a notification, which leaves the user's prompt free and is the only approach that works when several of these runs are in flight at once.

Write the monitor script so that **every terminal state produces a line**. Silence must never be indistinguishable from success — a monitor that only reports green stays quiet through a crashloop. Emit a line for success, failure, cancellation, and a blocked or manual pipeline, and for any new unresolved thread.

Poll the forge no more often than every 60 seconds; these are remote APIs with rate limits, and the review bot runs in CI, so the interesting events are minutes apart. Set `persistent: true` — a review cycle outlives the default timeout.

**A failed poll emits a line; only its consequences are tolerated.** `|| true` is right for a blip and wrong for anything that fails the same way every time. A missing binary and an unsupported flag fail on *every* poll, and a bare `|| true` turns that into exactly the silence the rule above forbids — the watch stays alive, reports nothing it was armed for, and never exits. So a non-zero poll writes a `POLL ERROR` line carrying the command's stderr. **One of those is a blip and the watch carries on; a few in a row is the permanent case, so the watch emits and exits.** Do not let it report the same failure every 60 seconds forever: `persistent: true` means nothing stops it on its own, and the `Monitor` tool stops a watch that produces too many events — so an unbounded error stream ends as a killed monitor whose last word was noise. A watch that cannot see is a terminal state like any other, and terminal states exit.

**Smoke-test the script before arming it.** Write the loop so a single pass is expressible — `MAX_POLLS=1 SLEEP=0` — run exactly that, and read what it prints. A real line about the merge request means the script works *on this machine*; empty output or a `POLL ERROR` means the monitor you were about to arm would have waited forever. It costs one command, and it is the only check that catches a tool this box does not have. Never infer the toolchain instead — these skills are shared across machines that have different ones, and the script is the thing that knows.

**There is a ready-made watcher, so prefer it to hand-rolling one.** `~/.claude/tools/forge-watch/watch.sh <owner> <repo> <number>` emits one line per change, repeats nothing per commit, gives up after three consecutive failed polls, and takes `MAX_POLLS=1 SLEEP=0` for exactly the smoke test above. **It ends only on the request's own end states** — merged, closed, the poll budget, or a watch that cannot see. Checks going green is a line and never an exit, because green on an open merge request is the ordinary mid-run condition of one waiting on a verdict or another push, and a watch that exits there leaves the rest of the run unobserved. **It also reports whether the request can merge at all**, which is the one state no check can tell you about: where the pipeline runs against a merge commit, a conflicted request gets **no checks whatsoever**, because that commit cannot be created while the branch conflicts. So the conflict used to arrive as `CHECKS none reported yet` for as long as it lasted — the same line a healthy request emits in its first few seconds, which is a permanent condition reported in the words used for a transient one. It is now a `MERGE conflicting` line naming the consequence, beside a `MERGE behind` line for a forge that requires an up-to-date branch. Both are reported and **neither ends the watch**, because a conflict is resolvable and the watch has to survive it to see the checks that follow. It makes one `gh api graphql` call per poll and uses nothing else, which is what lets it run on a box with no external `jq` and a `gh` too old for the `--json` flag this step used to reach for. Write your own only when what needs watching is not a change request.

**Pass it `--checklist <items>.json`, always.** With that flag every poll syncs the page's forge-observable items — `open`, `pipeline`, `threads`, `merge` — from what the poll already saw, so the checklist tracks the change request whether or not anything remembers to tick it. It costs no extra API call: the watcher is already holding the state, review decision, unresolved-thread count and per-check conclusions. It syncs four more from **local git and the request body** — `arm`, `commit`, `implement` from the branch's own commits and the session marker, `describe` from prose beyond the checklist link, and `ledger` from the decision fold being present in the body, which is what discharges that item once Step 4b or a refresh has put the fold there. The items it does **not** touch are the ones nothing can observe — `plan`, `review` (the swarm), `link`, `basecheck`, `apply`, `diagram`, `verify`, `close` — and those stay yours to tick. **`basecheck` is the one on that list that looks derivable and is not**: git reports the sibling count, but the count's meaning depends on when it was taken, and a zero read on the watcher's first poll would record a permanent waiver that is false by the merge. **A derived `ledger=done` means the fold exists, never that it is current**; keeping it current is the refresh rule in **The decision record**, and nothing mechanical can see a ledger entry that was never written out. A `skipped` item is never revived. This is the mechanism that keeps the page true across a long run; the Stop gate is only the backstop for the items it cannot see.

```bash
cd /tmp && ~/.claude/tools/forge-watch/watch.sh --checklist <abs path>/<items>.json --repo <the worktree path> <owner> <repo> <number>
```

The `cd` is not decoration and the rule below is what it satisfies. Two consequences of it are, and **both are required rather than tidy**. The items file goes in by **absolute path**, because the working directory is no longer the worktree. And `--repo` names the checkout, because `reconcile` resolves the repository from **its own working directory** when nothing tells it otherwise — so with the `cd` and no `--repo` it reads `/tmp`, finds no refs, and leaves `commit` and `implement` **pending for the whole run while still exiting 0 and printing `unchanged:`**. Measured both ways: from the worktree it reports `(commit=done, implement=done)`, from `/tmp` it reports `unchanged:`, and from `/tmp` with `--repo` it reports `(commit=done, implement=done)` again. That is the *absence is not evidence* failure this file keeps rediscovering, arriving as a side effect of a fix for a different one — the `cd` buys a watcher that outlives the worktree, and it would have silently bought two dead checklist items with it.

**The adapter prints one JSON object per line, so parse line by line — and a parser that cannot parse emits.** A `gitlab-api.sh` subcommand prints one JSON object per line and never an array — many lines for a multi-item one, exactly one for a single-item one. A couple print plain text instead, which is exactly why `help` carries a shape per subcommand rather than leaving you to assume one. A whole-stream `json.load` therefore works on the single-item subcommands and throws on the rest, which is how a parser written against one and reused for another fails. Run `gitlab-api.sh help` and read each subcommand's shape column rather than assuming. Then note that an `except` which exits 0 on a parse error is the worst failure available here, because it turns a broken parser into a silent healthy report: the monitor renders no output as "nothing to report", so a blocking review arrives as zero unresolved threads. Emit a line naming the parse failure and the text that caused it. An empty answer is **zero bytes** rather than an empty array, so give the nothing-to-report case a line of its own too.

**Never let the monitor's working directory be a path this run can delete, and the `cd` in the recipe above is how that is satisfied.** A watcher running inside the worktree that Step 10d reclaims fails on the harness's trailing `pwd`, so a script that exited 0 is reported as exiting 1 — a broken watch at the exact moment the run is trying to confirm a deploy. **On a `--branch new` run the session is inside that worktree by construction**, Step 2e having entered it with nothing leaving until Step 10d, so this rule used to prohibit the only state available and name no way out. `Monitor` has no `cwd` parameter — its script runs in the same shell environment as `Bash`, which is the worktree — so the move is in the command itself.

**It is accepted because it names no `git`.** Measured from inside a worktree: `cd /tmp && watch.sh … | grep …` runs, outside path and pipe and all, and reported `REVIEW` and `TERMINAL merged` lines. The isolation guard's `cd` refusal is scoped to a command that changes directory before running `git`, and `watch.sh` shells out to `gh api graphql` and names none. **Do not read that as the guard permitting `cd` generally** — `cd <the shared checkout> && git status` is refused, measured in the same session, so a watcher command that ever grows a `git` call loses this route and needs the fallback below.

**Go to a path outside every repository rather than to the main checkout.** Both are accepted today, measured; they come apart on that same `git` clause, where `/tmp` still runs and the shared checkout is refused. Choosing the one that survives a watcher command gaining a `git` call costs nothing now.

**Where a watcher genuinely cannot move, the ordering is the fallback.** The watch ends on the request's own end state and Step 10d runs after it, so `TaskStop` on the monitor before `ExitWorktree` is what guarantees the cwd is never deleted under a live monitor — state it rather than leaving each run to re-derive it. Measured on a run that merged directly under the merge claim, `watch.sh` delivered `TERMINAL merged` and ended its own stream before `ExitWorktree` with no `TaskStop` needed, so the explicit stop is the guarantee rather than the usual case. **The prohibition keeps its full force for a watcher armed on something that outlives the merge**, which is what it was written against.

When the monitor's notification arrives, continue from Step 6. Between arming it and that notification, the turn is over: answer anything else the user asks normally.

**Never yield with nothing armed.** This step is where the rule is easiest to break, because arming the watcher and ending the turn look like the same action and are not. Before ending **any** turn, confirm something will cause the next one — a running workflow, a `Monitor`, a scheduled wakeup. The run checklist's *waiting on* column is the query: if no item is in flight, nothing is going to wake you. The page says so in as many words, which is the point of computing it there rather than trusting a reading of the transcript.

So the last thing this step does is record what it armed, which is also what makes the claim checkable:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'pipeline=in-flight:a Monitor on the pipeline' \
  'review=in-flight:workflow <wf id>' --publish
```

It prints `armed: Waiting on …` or `stalled: N items outstanding and nothing is in flight`. The second answer is the defect, before the turn ends rather than after.

With an empty queue and budget intact, **do the next item in this turn** instead of announcing it. Announcing is the specific failure: a run said *"remaining tonight: the C and D review swarms — starting the first now"* and then ended the turn without starting it, with both earlier panels already finished and nothing in flight. Had the user not replied, it would have idled until morning behind a transcript that read like work in progress. If the queue is genuinely empty because everything left is blocked, say which items are blocked and on what, then pause — so silence is never ambiguous between *working* and *stopped*.

## Step 5b: The Review Swarm — launched with the watcher, not after it

When `--review` resolved to `true` — off this machine's `fix_review`, or off the invocation, or off a mid-run amendment — invoke the `review-code` skill using the `Skill` tool **in the same turn that arms the monitor**, with no arguments — the branch is pushed, so its Local mode diffs exactly what the merge request contains.

Arm the monitor first and launch the swarm second, then yield once for both. Neither is a precondition for the other: CI and the forge's reviewer are already running on the push, and the swarm reads the diff from disk. Waiting for one before starting the other adds a full swarm's latency to a run whose entire purpose is to need nothing from anybody.

**Why an unattended run wants both reviews.** The forge's reviewer makes a single pass over the finished diff. The swarm attacks it from independent angles and then has a panel of skeptics try to refute every candidate finding, so what it reports has already survived a filter the bot never applies. Interactively that is a nice-to-have, because a human reads the diff before it lands. Here there is no such human: the review *is* the only thing standing between this run and the default branch, which is the same reason Step 1 forces a merge request in the first place.

The swarm's completion notification wakes you exactly as the monitor's does. When it is the swarm that woke you, its confirmed findings are a new source of review feedback — go to Step 6 and let them enter the loop where a bot's threads do.

**The swarm runs once per run, not once per round.** It reviews the diff as first pushed, and re-running it after every round would spend a fleet re-reviewing code it has already passed.

**Where a round changed the shape of the change rather than patching it — a redesign, not a fix — a second pass is worth *offering*, and never launching.** Say in one line that the shape changed and that a re-run is available, then carry on with the round; the user answers or they do not. The flag authorised **one** swarm, and a second costs the same ~4M subagent tokens and quarter of a session window the first did, so the budget decision is theirs and not one of the calls the standing instruction hands you. The global `CLAUDE.md` carves budget out of *trust your judgment for everything after the code is written* for exactly this reason. This sentence used to read "one re-run is justified when…", and a run cited it to spend a second swarm nobody had asked for — the condition was real and the authority was never here.

**Never report a change request as ready while a review you commissioned is still running.** The user reads "green, mergeable, no reviewer configured" as "this is waiting on me" — and on a repository with no reviewer of its own they are right to read it that way. So they merge it, and the review's findings land afterwards with nowhere to go.

That is not a hypothetical. A run reported a merge request as `MERGEABLE/CLEAN`, said the forge's reviewer could not run in that repository, and then yielded the turn with the substitute review still in flight. The user merged it, which was the correct reading of what they had been told, and the findings then needed a second change request. **The run caused that, not the user.**

So while a review is outstanding: either say nothing about mergeability, or say in the same breath that it is not ready and why. One line is enough — *"holding this until the review I started comes back."* And never describe an absent reviewer without naming what is standing in for it and when that will report.

If `review-code` errors or is not installed, record that in the run notes and continue on the forge's reviewer alone. A missing swarm degrades the review; it never stops the run.

When `--review` resolves to `false`, skip this step in silence — do not mention the swarm you did not run, do not offer it, and do not treat the forge's reviewer as a lesser substitute in the run notes. It is the review this run was asked for.

## Step 6: The Review Loop

Each time the watcher wakes you, gather the current state — MR state, pipeline status, approvals, unresolved threads — and then branch **in this priority order**. The ordering is not arbitrary and is the most commonly botched part of this flow:

> **Review comments outrank CI, always.** Addressing comments means pushing, and every push starts a new pipeline. Waiting for a red or running pipeline before handling open threads throws away a complete CI run, every time.

1. **Unresolved threads exist, or the Step 5b swarm has reported confirmed findings** (whatever the pipeline is doing) → invoke `fix-feedback --autonomous` with the `Skill` tool, **passing that argument string and nothing else — no merge request URL**. It takes both sources as one queue: it reads the swarm's findings out of the conversation, and its Step 3b posts every finding the merge request does not already carry as an anchored comment *before* fixing any of them — so a swarm finding becomes a thread on the merge request like any other, and survives this run. If the pipeline has also failed, diagnose it in the same pass and fold the fix into the **same push** — never push twice. Then return to the watcher.

   **The invocation form is stated rather than left to inference, and that is the fix for a real failure.** This branch used to describe the gathering behaviour it wanted — the mode that takes its findings from the conversation — without ever saying to omit the argument. A run here is holding the merge request URL and has been using it for everything else, so passing it is the natural move, and it was the wrong one: the URL selected that skill's Mode A, whose queue was built from the fetched threads alone, and the swarm's findings were discarded. It happened twice, on runs holding 4 and 18 confirmed findings, and both survived only because the run re-read the mode table and assembled the queue by hand. The URL also buys nothing — Step 3b.1 resolves the merge request from the branch itself, so the skill posts to the right place without being told where it is. Both of its modes now build one queue from every source, so passing the URL is no longer destructive; name the form anyway, because a step that leaves it to inference is how that happened.

   **Re-tick `review` as you start working the findings, naming the work rather than the workflow.** `review=in-flight:working N confirmed findings` — because the swarm's handle is now a workflow the `Stop` hook can see has finished, and an item still advertising it reads as an obligation whose waker is gone. That is exactly what the hook is built to hold on, so leaving the handle there earns a hold on a run that is doing the right thing. The handle was the truth while the swarm ran and stops being the truth the moment it reports; one tick in the same batch as the `fix-feedback` invocation keeps the page honest and the gate quiet.
2. **Pipeline failed, no open threads** → Step 7.
3. **Approved and green, with every review this run commissioned already reported** → Step 8. Approved and green while the Step 5b swarm is still in flight is **not** this branch — that is branch 5, keep waiting. On a repository with no infrastructure plan this distinction costs one wait; on one with a plan, Step 8's gate depends on it.
4. **Approved, pipeline still running** → keep waiting.
5. **No verdict yet** → keep waiting. Do not babysit jobs unrelated to the review.

**A `MERGE conflicting` line outranks every waiting branch, because nothing is coming.** Branches 2, 4 and 5 all assume something is on its way, and a conflicted request has nothing on its way: where the pipeline runs against a merge commit there are no checks to finish, and where the reviewer runs as a CI job there is no verdict that can ever arrive. So branch 5 waits out the whole window on a permanent condition — which is the defect this line was added for, observed twice. Resolve it instead: merge the base in, or rebase, and push. **If threads are open too, fold both into the same push**, exactly as branch 1 requires and for the same reason — a conflict resolution is a push like any other, and two pushes throw away a CI run. A `MERGE behind` line is the same shape with a smaller cause, the forge wanting an up-to-date branch, and the same answer: merge the base in and push. Neither line ends the watch, so there is nothing to re-arm — it survives both and reports the checks that follow the push.

**Before waiting on a verdict, confirm the reviewer can actually run in *this* repository.** Step 0's values are read from one machine-wide config, so `review_bots` and `review_job` are whatever the user's main repo uses and say nothing about the repo this run is in. Check that the job exists here — look for `review_job` by name in the repository's own CI configuration, and confirm the pipeline running on this MR lists it among its jobs — before branch 5 can ever be correct. A configured reviewer with no such job in the repository produces a verdict that *cannot arrive*, and branch 5 then waits forever on it. The same goes for the forge's own approval verdict: where the repository has no approval rule configured it stays permanently empty, so an empty verdict is not evidence that review is outstanding. When the reviewer cannot run here, say so once and substitute a review you perform yourself, sized to what the change actually contains — then merge on green CI plus that review. Never report a reviewer as silent when it was never installed.

**Confirm the watcher is still alive before yielding on any of branches 1, 2, 4 or 5 — and re-arm it if it is not.** The watcher exits only on the merge, a close, its poll budget or three failed polls, so after a push it is normally still running and there is nothing to do; this is a backstop rather than the mechanism, and it costs one glance at the monitor. The reason it is written down is that it was once load-bearing and silently unsatisfiable: the watcher used to treat every check going green as a terminal state, so on an open merge request it exited the moment CI passed. A review round is *expected* to push again, which means `green → push → green` is the designed happy path and the watch was guaranteed to be gone before the second push — while branch 1 above ended "then return to the watcher" and nothing anywhere re-armed one. A run spent an hour that way: approved, conflicted, and watched by nothing. If the monitor has stopped, arm a fresh one exactly as Step 5 says, `--checklist` included.

Two facts that look like failures and are not:
- **A push re-triggers the review.** That is the loop working. **Whether it also revokes the approval is the repository's own setting and never a given** — where the default branch carries no stale-review rule the approval is never withdrawn, so it survives the push and sits there reading as consent for a tree no reviewer has seen. Measured on this repo: the default branch is unprotected, so there is no dismissal rule to be switched on, and that is the ordinary state of a personal repository rather than a misconfiguration to correct. So a surviving approval is not evidence of a fresh one. What the push does produce is a new run of the review job, and that is the thing to read — Step 9's *Re-read the verdict here, as late as possible* has the fields and which of them answers which question.
- **Replies alone do not trigger a fresh review.** If a round produced only replies and no commits, there is nothing to push and therefore no new pipeline. Re-run the `review_job` to request a new verdict. Assigning the bot as a reviewer in the forge UI does nothing when the review runs as a CI job. If `review_job` is empty, say so and wait for a human instead.

**Cap the loop at `--max-rounds` rounds with the same thread** — the value Step 0 resolved, which an amendment may have moved since. Ping-ponging with a bot past that point is a sign the disagreement is real; escalate per Step 10 rather than continuing.

## Step 7: CI Failures

Read the actual log before classifying. Do not blind-retry — this is where autonomous runs do the most damage, by retrying a real failure until it looks flaky.

| Class | Evidence | Action |
|---|---|---|
| **Real failure** | The error traces to code this branch changed; reproducible locally | Have the implementer fix the cause, fold into the next push |
| **Infrastructure flake** | Runner system failure, network or DNS error, image pull failure, 5xx from a dependency, timeout in a step unrelated to the change | Retry the job, keep watching |
| **Flaky by design** | Fails intermittently regardless of this change; same job red on recent default-branch pipelines; passed on retry with no code change | Retry to unblock, record it for the user in the final report, and carry on |

Check whether the same job is failing on recent **default-branch** pipelines before calling anything flaky — scoping that query to this branch biases every answer toward "flaky".

**A job that fails the same way twice is not a flake.** Reclassify it as a real failure and fix it.

Job ids are per-pipeline: after any push, re-resolve the pipeline and its jobs before retrying or fetching a log.

## Step 8: Infrastructure Apply Gate

**Skip this entire step when `iac_bot` is empty.** Otherwise the branch may contain an infrastructure plan that has to be applied from the MR branch *before* the merge, because merging an unapplied plan ships code whose infrastructure was never created. **That premise is about a merge, so it falls away when there is none**: on `--merge false` nothing is applied here either, and the subsection below says why.

Detect it: fetch the MR's raw notes (not just discussion threads — the bot usually posts plain notes, which a thread-only fetch discards) and look for notes authored by `iac_bot`. None means this gate does not apply; go to Step 8b.

### A green plan is not a reviewed change

**The review has to have passed before the apply comment goes up.** A successful plan says the configuration is valid and shows what would change; it says nothing about whether that change should happen. The apply is the step that touches real infrastructure and the least reversible thing this run does — a destroyed resource, a recreated database or a rotated credential is not undone by closing the merge request afterwards. So the apply waits on the same review the merge waits on, and it waits on it **first**, not alongside it.

Posting the apply comment requires all of these. Check them in order, and check them again after any push, since a push revokes the approval and re-triggers the review:

1. **Every review this run commissioned has reported.** The forge's reviewer has produced a verdict, and — where `--review` resolved to `true` — the Step 5b swarm has finished. Both where both are relevant. A swarm still in flight is a review that has not reported, however green the plan and the pipeline are.
2. **The verdict is a pass**, not silence. An approval, or a review whose findings are all resolved. A verdict that cannot arrive is not a pass either: where Step 6 established that the configured reviewer is not installed in this repository, that review does not exist and condition 4 governs.
3. **No open feedback is left on the change.** No unresolved reviewer threads, and every confirmed swarm finding either fixed or answered on its thread. An open finding is feedback that may change what the plan does, and applying first spends the review.
4. **Where no review of any kind was available, review it yourself before applying.** Both absent — no reviewer installed here and `--review false` — means nothing has read this change but the bot that planned it. Do the review yourself, as Step 6 already requires when the configured reviewer cannot run: read the plan output directory by directory, read the diff against what the plan says it will create, change and destroy, and record in the run notes that it was your own review and what you checked. Then apply. **Never apply on a green plan with no review of any kind behind it** — that is the case this gate exists for.

A plan that would **destroy or recreate** anything is a Step 10 escalation whatever the review said. Raise the question there rather than settling it inside your own review.

**`--merge false` switches this step off. Never post the apply comment on a held run.** An apply is not a step towards landing an infrastructure change — it *is* the landing, and the merge behind it is bookkeeping. For application code the merge is the irreversible step and the deploy follows it; here that order inverts, which is why this step already calls the apply the least reversible thing the run does. A flag whose whole purpose is *do not land this without me* cannot cover only the cheap half of landing it. The asymmetry settles the rest: holding the apply costs a change that is reviewed and ready with its plan unapplied, which the user discharges with one comment, while applying under `--merge false` costs infrastructure nobody agreed to and is not undone by closing the change request afterwards.

**This reverses what this step used to say**, so the old reasoning is recorded rather than deleted: the gate was held to be the review rather than the merge, so the apply went ahead once the review passed and only the merge waited for a human. That was right about ordering and was answering a question nobody asked. The flag is not a claim about where the apply sits in the sequence — it is the user withholding consent to land the change at all, and on an infrastructure change the apply is where landing happens.

**The plan is not withheld, only the apply.** The bot posts the plan on the push and this step never suppresses it, so a held run hands over strictly more than a held code change does: a reviewed diff with the exact set of resources it would create, change and destroy, already rendered where whoever applies it will be looking.

**Expect the forge to call the change not mergeable, and say so rather than leaving it to be found.** Where the bot publishes an apply status and the repository requires it, the one unmet check on a held run is the one this step deliberately refused to satisfy. That is the intended outcome and not a failure to drive the pipeline green — but a run reporting *green, reviewed and ready* over a required check it is holding red has misreported the only thing the user needs to know. Step 9's hand-over line and Step 11's ping both name the unapplied plan for that reason.

On a held run go to **Step 8b** with the plan unapplied, and then to Step 9, which is where the run ends.

In a stack, each member clears its own gate. A predecessor's review says nothing about this change.

**Where `merge_claim_label` is set, join the merge queue and take the mutex before the apply rather than before the merge.** The apply is the landing of an infrastructure change, so a second run applying between this apply and this merge is the defect Step 9's mutex exists against, one layer down. Step 9's *Serialize the merge* subsection owns the sequence and the release; this step owes it only the earlier start.

### Running the apply

**Only on `--merge true`.** A held run never reaches this sub-step — it has already gone to Step 8b.

Collect every directory the bot reported a plan for using `iac_plan_marker`. Run the apply by posting the comment the bot expects, once and idempotently. Then wait — via the watcher, not a sleep loop — until **every** planned directory has reported `iac_apply_marker`.

- Every planned directory shows the apply marker → tick `apply=done` and go to Step 8b.
- An apply reported an error → **stop, do not merge, and escalate.** A failed infrastructure apply can leave partial state, and that needs a person. Re-tick the item with the failure as its blocker rather than leaving it claiming to be in flight behind a wait that has ended.
- Nothing yet → keep waiting.

**The `apply` item is ticked in the same batch as the comment that posts the apply**, `in-flight` with the planned directories as what it waits on, because it is the one item on the page whose step mutates real resources and the only evidence a reader has that it happened:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'apply=in-flight:the bot applying <the planned directories>' --publish
```

This item exists only on a run whose checklist was seeded with `--iac`, which both fix skills resolve at their Step 2b, and only alongside `--merge` — so a held run reaches Step 8b with no `apply` item and owes nothing here. **A seeded item nothing ticks is the same defect as a flag nothing passes**, one step further on: the page would hold every later turn end on an obligation that had in fact been discharged.

The gate also sits after the forge's own approval requirements for a practical reason on top of the review one: the bot will usually refuse to apply before the MR meets them.

## Step 8b: Attach the Diagram — while the branch still exists

**Runs when `--diagram` is true and this run opened a merge request.** Skip it in one line otherwise. On a `--branch default` run the fix skill drew the diagram at its own diagram step, so there is nothing to produce here — carry the link it handed back into the Step 11 report and the ticket comment.

**This attach used to live at Step 11, after the merge, and there it could not work.** The reasoning for drawing late was sound; its consequence was not. By Step 11, Step 9 has merged, **Step 9a has deleted the source branch** and **Step 10d has removed the worktree**. `changes-diagram` derives its base as `merge-base(<default-branch>, HEAD)` and diffs base → **working tree**, so once the merge has landed the working tree *is* the default branch, the diff is empty, and that skill's own instruction is to stop and say there is nothing to draw — it names an already-merged branch as the likely cause. So a `--diagram true --merge true` run reached its diagram step and correctly declined to draw one, and because a failed diagram never fails the run it said so in one line and carried on. The flag the user paid for produced an apology. The one earlier run that has a diagram has it only because the base was passed by hand.

**The code has already stopped moving here, which is what makes this the right place rather than a compromise.** The review is settled, every thread is clear and no further push is expected, so a diagram drawn now is a diagram of what merges. It sits *after* Step 8 rather than before it because the apply gate can send a run back to Step 6 with a code change, and a diagram of the branch as it stood before that change is exactly what this step exists to avoid.

Invoke `changes-diagram` with the `Skill` tool and **pass it no base**. The derived one is correct here, and that is the whole reason for running at this point; supplying one by hand is the workaround this step removes. Then add its link to the MR description. **Add it bare**: `**Diagram:** <url>`, on its own line, with nothing after the URL. That skill tells you in chat what the page embeds and who can reach it, and none of that belongs in the description (Rule 17).

**Put the line above the decision-record fold, not at the very end.** The fold may already be in the description by now — it goes in as early as Step 4b and is rewritten whenever the ledger grows — and it owns the last position, because it is the block that keeps changing. Appending blindly at the end puts the diagram link *inside* or below a collapsed fold, where the one reader it exists for will not see it.

**Record the url and its update hash with the run state, because this step can run more than once.** Step 11 could not: it sat after the merge and was reached once. Step 8b sits on a cycle — Step 9's late verdict re-read sends a blocking verdict back to Step 6 branch 1, `fix-feedback` pushes, and Step 6 branch 3 returns through Step 8 to here. So a second visit is the ordinary shape of a run that took a review round, not an edge case.

**On a second visit, redraw the same page and append nothing.** Both halves matter and they fail in opposite directions. **Redraw**, because the round pushed code and the diagram drawn before it is now stale — which is the staleness this step exists to prevent, so skipping outright would trade a duplicate line for a wrong picture. **Onto the same page**, by passing `changes-diagram` the hash you recorded: it revises in place and the link holds, where a fresh invocation with no hash mints a second page on the self-hosted store and leaves the url in the description pointing at the older one. Then **append only when the description carries no `**Diagram:**` line** — after a redraw it already does, and that line is still correct because the url did not move. This is Step 4b's "this step is already done" and Step 8's "once and idempotently" applied to the one step that previously needed neither.

**It never fails the run and never holds the merge.** A diagram that errored, is unavailable or is not installed is one line and then Step 9. Do not retry it, do not draw it yourself, and do not wait on it — the merge does not depend on a picture.

Then go to **Step 9**. On `--merge false` that is where the run ends, so the diagram is attached to a merge request that is still open, which is when a reviewer can act on it.

## Step 9: Merge

### Account for what landed on the base — on a held run too

Several of these runs per repository is the normal mode of work, and the isolation between them is physical only: a worktree each, one branch each, and nothing that lets a run learn another exists. Each one cut from a freshly fetched default branch at Step 2 and has not looked since. So before anything lands or is handed over, ask what arrived underneath it.

Three commands, one per call, and they cost nothing on a repository with one run in flight:

```bash
git fetch "$DEFAULT_REMOTE" <DEFAULT_BRANCH> --quiet
```

```bash
git merge-base HEAD "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"
```

```bash
git rev-list --count <merge base>..$DEFAULT_REMOTE/<DEFAULT_BRANCH>
```

**Zero means nothing landed since this branch was cut.** Tick `basecheck=skipped:<reason>` and go on. Where an earlier round already ticked it `done`, leave it `done`: zero then means nothing landed since that round.

**Read the merge base in its own call and write the SHA into the next command as a literal.** This step is reached from inside a worktree on every `--branch new` run, which is this machine's default, and the one-line form — `git rev-list --count $(git merge-base …)..` — is refused there: *names git in a form too complex to verify that it stays inside the worktree*. Measured from inside one, against the live guard, which is also what settles the shape of the fix: two plain `git` lines in a single call **run**, so the newline is not what offends here. Do not read that as naming the substitution instead — a lone `DEFAULT_BRANCH=$(git …)` capture runs too, and so does the backtick form, so what is over the bar is the whole command's static complexity rather than any one shape. Do not read this as a reason to split every block that names `git`. Shell state does not survive between calls either — only the working directory does — so the SHA cannot be carried in a variable and has to be pasted in. `changes-description` Step 1a and `changes-branch` both already prescribe exactly this, which makes it the house form rather than a local workaround. The step that prescribes a command the guard refuses prescribes nothing, and at the merge boundary a run left to invent its own is improvising about whether the tree it is about to land on was ever tested.

**Nothing derives this for you, and the reason is worth holding on to.** The count is observable, but what it *means* depends on when it was taken: a branch cut from a freshly fetched base reads zero at the start of every run, so a waiver recorded from an early reading is permanent — a skipped item is never revived — and false by the time the merge comes round. An unfetched ref reads zero whatever has landed, and merging the base in moves the merge-base and returns the count to zero with the work still owed. All of that was reproduced, which is why `basecheck` sits with `plan` and `review` among the items only the run can discharge, and why the reading that discharges it is the one taken under the claim rather than this one.

**On a merging run this read is the early one, not the deciding one.** It runs here so a `--merge false` hand-over has an answer, because such a run never reaches the merge queue. A run that is going to merge takes the claim first and reads again underneath it — *Serialize the merge* step 2 — because only then can nothing land while you look.

**Non-zero is the number of sibling commits to account for**, and the work is three things in order.

First the mechanical check, which touches no worktree and so runs from wherever the session stands:

```bash
git merge-tree --write-tree "$DEFAULT_REMOTE/<DEFAULT_BRANCH>" HEAD >/dev/null
```

Exit `1` is a textual conflict to resolve before going further. **Exit `0` is weaker than it looks, and this is the whole reason the step exists.** Measured on git 2.54.0, two branches off one base:

| Overlap between the two branches | exit | reported |
| -- | -- | -- |
| Same lines of the same file | 1 | yes |
| Adjacent lines | 1 | yes |
| Same file, 33 lines apart | **0** | **no** |
| Different files entirely | **0** | **no** |

The two rows git calls clean are the ones that ship broken code: two runs editing distant parts of one file, and two runs editing different files where one breaks the other's contract — a changed signature in one branch and a new caller in another. Both merge clean and both go green.

Second, scope the question to what actually landed. Two calls, both taking the merge base you read above as a literal — the same SHA, for the same reason:

```bash
git diff --name-only <merge base>..$DEFAULT_REMOTE/<DEFAULT_BRANCH>
```

```bash
git diff --name-only <merge base>..HEAD
```

A file in both lists is the same-file-distant-lines row. For the cross-file row, collect the symbols the sibling commits changed and grep this branch's touched files for references to them — that is the signal git has no way to produce. Add `--diff-filter=A` to the same two diffs to list what each side adds.

**The sibling side is only the commits the count reports.** Read the merge base fresh every round, and never paste one from an earlier round. After an earlier round's merge, the merge base is the base tip that round covered, so the count, both diffs and the question below cover only what landed since. A pasted earlier SHA recounts commits already covered and pays an agent for them again.

**Ask every later question against the merged tree, and merge only once the count above is read.** The two diffs say what each side changed; whether they interact is a question about the tree they make together, and reading the merged file answers it where comparing two diffs guesses. So merge the base in here — **this is step 3's merge, placed, and never a second one** — and never ahead of the count, because merging moves the merge-base and returns that count to zero with the work still owed, which is the hazard named above. On a zero count there is no sibling commit to merge and nothing to ask.

**Then run the repository's own test command on the merged tree** — the one its CI runs, so every check CI runs is run here rather than left for an agent to remember. A red suite is a finding and takes the route below. **A suite that cannot run here is not green**, whatever stopped it: it earns no skip, and the agent spawns. This is the one credential failure that does not fire **The re-auth gate**, because the suite only earns a skip here and blocks nothing. Say in the report that it could not run, and why.

Third, decide whether the semantic question needs an agent. **Prose is an allowlist**: a path is prose when it is a `README*` or `CHANGELOG*` file, an `AGENTS.md` or a `CLAUDE.md`, or anything under `docs/`. **Every other path is code**, a `SKILL.md` and every other markdown file included, because a skill file is instructions a run executes. Scripts, tests, hooks and configuration are code too.

**Skip the agent only when all four hold:**

- every path in both lists is prose, or no path is in both;
- the symbol grep above found no reference;
- no side adds a test, checker or CI file while the other side's commits touch any path outside the prose allowlist;
- the suite is green on the merged tree.

**No shared path does not earn the skip on its own.** That is the different-files row of the table, the one a changed signature and a new caller produce, and the symbol grep is what answers it. **The green suite is what makes a shared `CLAUDE.md` safe to skip**: checkers pin that kind of prose, and the suite runs them. Drop that condition and a prose-only overlap is evidence of nothing. Read the base tip the round covered, in its own call:

```bash
git rev-parse "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"
```

Then record the skip with that SHA as a literal:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'basecheck=done:prose-only overlap, suite green, no agent; through <base tip sha>' --publish
```

Otherwise hand **one** agent both diffs and one question: *does either change invalidate an assumption the other relies on?* It answers with a `file:line` or says plainly that it found nothing. **One agent, not a panel** — Rule 18 governs this, and a swarm per merge is exactly the over-correction that rule exists to name. Record its answer the same way, as `basecheck=done:<verdict>; through <base tip sha>`.

**That agent writes nothing under the repository, and the read when it returns is what makes that true.** Put it in the prompt: it creates, edits and deletes nothing under the repository, it copies anything it needs into a `mktemp -d` of its own, and it removes that directory before it finishes. Then read the tree yourself the moment it answers:

```bash
git status --porcelain --untracked-files=all
```

**The prompt is the weaker half and the read is the stronger one, which is the opposite of how the two read on the page.** That clause was given to two agents at this very step — the second of them warned by name about the first's violation — and both wrote into the repository anyway. Both disclosed it, both cleaned up, and both reported a clean tree afterwards, so self-reporting is not the gap either: the writing had already happened and the verification was honest. A new path here is a finding to report rather than something to stage, and reporting it **here** is what makes it attributable, because the same file found three steps later belongs to nobody.

**The `file:line` it answers with has to name a line on this branch's side.** That is the line a reviewer would change, and it is the only line that can ever anchor. Measured in a planted repository: a line the base contributed appears **zero** times in the merge request's own diff both before the base merge and after it, because the merge moves the merge-base and leaves the sibling's lines standing on both sides of it, while this branch's own line appears in both. So an interaction locatable only in what the base contributed has no line to anchor to — that is a fact about the diff rather than about the push, and no ordering below repairs it.

**Push that merge before routing the finding.** `fix-feedback` posts each one against the merge request's **pushed head** — its `create-diff-comment` sends that head's sha as the commit to anchor against, and the forge resolves the line inside that commit's diff — and that skill is forbidden from pushing by its own Rule 2, so the push is this step's or it is nobody's. Observed on OLY-307's run: the base merge sat local and unpushed when the finding was posted, the forge refused the line as unresolvable, and a finding whose whole subject was two edits meeting at one line degraded to a file-level note with the line it cited discarded. **No path gains a push by this**: only a non-zero count can produce a finding, step 3 pushes on that path anyway, and this is that same push taken before the routing instead of after it. A zero count produces no finding and still pushes nothing.

**A finding with no line on this branch's side is file-level by construction, so ask for that and say which it was.** `create-diff-comment` takes `-` in place of the line for exactly this, and letting the line be rejected instead arrives at the same comment through a refusal while reporting a line the reader cannot use. `fix-feedback` Step 8 already requires every unanchored note to be named with its reason, and the two reasons are not equal: *the finding's subject is a line the base contributed* is the honest one, and *the branch was not pushed* is the one this step exists to stop producing.

**Routing: a real finding is review feedback.** It goes to **Step 6 branch 1** through `fix-feedback`, never straight to a fix, because a change made here is a change nobody reviewed. **Where this run holds the merge queue, release it first** — a change request going back for a review round is not ready to merge, and holding its place would stop every ready one behind it. It re-joins at the back on the way through this step again. Nothing found is one line in the report, `basecheck=done` with the base tip it covered, and the run proceeds.

**This is a checklist item rather than a paragraph, and `tick` enforces it.** The arming instruction appeared in this file twice and a real run skipped it anyway; that is the whole reason the run checklist exists. So `run-checklist.py tick` refuses to put `apply`, `merge` or `ready` in flight or done while the paired `basecheck` is still pending, matched on the suffix so a stack's `merge@2` answers to `basecheck@2` and never to a sibling's. Both ways through fit in the same command as the tick they unblock. **`apply` is in that set because the apply is the landing** on an infrastructure change, at a step before the merge — a gate that caught only the merge would fire once the infrastructure had already moved.

**Check `--merge` before anything else below this point.** When it is `false`, this step is where the run ends: the merge request stays open and unarmed, and you go straight to Step 11 to report. Do not merge, do not enable auto-merge, and do not ask whether they have changed their mind — the flag was set before the run started precisely so that nobody has to be available now. Say in one line that the merge request is green, reviewed and ready, held unmerged per `--merge false`, and give the link. **The base check above still ran**, and its result belongs in that line: handing over a change request whose base moved underneath it, without saying so, hands over the defect along with it.

**On an infrastructure change that line says the plan is unapplied**, because Step 8 held the apply along with the merge. Name applying as the user's action, and never call the change ready to merge: where the bot publishes a required apply status it is still red, deliberately, and that is the one fact the hand-over exists to carry.

Everything below applies only when `--merge` is `true`.

### Re-read the verdict here, as late as possible

**The state Step 6 gathered is already stale.** A reviewer can report between your last read and the merge call, and that window is exactly as long as this step takes. Observed on this repo: the reviewer requested changes 77 seconds before the merge, after the last state read, and the merge went through anyway. Nothing in Step 6 could have caught that, because the event had not happened yet when Step 6 ran.

So read the review verdict and the open threads **again, in this step**, in the last call before the one that merges. Two fields, and conflating them is what went wrong:

- **A review job going green is not an approval.** `review_job` passing means the reviewer *ran*. The verdict is a separate field — ask the helper's `help` for the one this forge uses — and a green check beside a rejecting verdict is the shape this failure takes. It looks like consent and is not.
- **Changes-requested blocks the merge outright**, however green the checks and however long the run has waited. An *empty* verdict is a different thing and is not blocking where the repository configures no approval rule (Step 6). Those two readings must never collapse into "no approval yet, carry on".
- **Neither field carries the commit its verdict was decided on, and the one that looks like it does is the trap.** The review listing prints a `commit_sha` per review, and it is not provenance: measured here, it named a commit created **1m33s, 5m04s and 8m32s after** the review was submitted, each time the merge commit a later push had produced. Nor is it reliably the head — on one of those same requests two earlier reviews still report a commit the head has long since moved past — so comparing it against `head_sha` settles nothing, the match holding for a verdict that moved exactly as readily as for one that did not. `review_decision` is decided for the change as a whole and carries no commit at all. The forge owns that field, so read it as the trap it is rather than substituting a value of this repo's own.

**What does answer *on which commit* is the review job's own conclusion on the current head.** The helper's check-listing subcommand resolves the head itself and lists the checks recorded against that commit, so `review_job` green there is per-commit evidence that the reviewer **ran** on the tree about to be merged. The fields that do *not* move are `review_id` and `submitted_at`, which is what makes them the discriminator: a review submitted after the head commit was created is a fresh verdict, and one submitted before it is being carried forward. Neither half is sufficient alone — the job says which commit, the verdict says what was decided. And where the default branch configures no stale-review rule (Step 6), nothing observable proves the reviewer *re-*approved; say so rather than reading a surviving approval as a fresh one.

A verdict that blocks **on a finding** sends you to **Step 6 branch 1** — it is review feedback and goes through `fix-feedback` — never to Step 11 and never to the merge. A verdict that blocks without having assessed the change is the third case in the section below, and `fix-feedback` has nothing to work with there. If the merge has already landed when you notice, say so plainly and do not revert it; the recovery is a follow-up change, per Step 4b.

**Read the verdict from the status call, not from the thread list.** A reviewer can submit a blocking review with an **empty body**, and `pr-reviews` drops empty-bodied reviews by design — so the thread list shows one ordinary inline comment, `mergeable_state` reads `clean`, and the only trace of the block is the `review_decision` field. Observed exactly that way on this repo. Use the helper's review-list subcommand (`pr-review-list`) when you need the reviews themselves with their ids and states; `pr-reviews` is for threads.

### A blocking verdict is a problem to clear, not a reason to stop

**Handing the user a button to press is not an escalation — it is the run giving up one step from the end.** This went wrong exactly once and must not again: a run drove a change to three green checks, got a single review finding that was *provably false*, rejected it with the evidence, then stopped and asked the user to dismiss the review by hand. Everything hard was already done. The user was away from the terminal, which is the entire premise of this skill, and the thing they came back to do took one click.

So when a verdict blocks, decide first whether the review made a claim about the code at all, and then whether that **finding** is right. Those are the only two questions that matter:

- **The finding is right, or you cannot show it is wrong** → it is review feedback. Step 6 branch 1, through `fix-feedback`, and fix the code. A finding you merely dislike is a finding you fix.
- **The finding is wrong, and you can prove it** — the claim is contradicted by the repository, by the diff, or by this change's own CI — then the verdict is stale and clearing it is yours to do. Answer it on the thread first, with the evidence, so the reasoning is on the record where a human reads it. Then work down the ladder below and keep going until one rung works.
- **The review makes no claim about the code** — its own body says it did not assess the change: a skip, a budget abort, a crash, a reviewer reporting that it could not read the diff. There is nothing to fix and nothing to disprove, so neither branch above applies. Establish it from the review body and, where the reviewer names a remedy, from whether that remedy can actually run: work the ladder anyway, then say which rungs you tried and what each one answered. Then dismiss it, with a message naming that the review reports no finding. This is the one dismissal that needs no disproof, because there is no claim to disprove.

Ask the helper's `help` for what this forge actually offers, and take the first rung it has:

1. **Re-run the review job** (`rerun-check`). Often answers `not rerequestable`, which is not the end of the ladder.
2. **Re-run the whole workflow run** (`rerun-workflow`). A check run and its workflow run are different objects, and the second is re-runnable when the first is not.
3. **Re-request the review** (`request-review`). This fires a reviewer whose workflow triggers on `review_requested` — check the repository's own trigger list rather than assuming it does not.
4. **Dismiss the stale review** (`dismiss-review`), with a message naming the evidence that disproves it — or, in the third case above, naming that the review reports no finding. The thread, your reply and the dismissal message all stay on the change request, so the judgment is auditable rather than hidden.

Three hard limits on that ladder:

- **Never dismiss a finding you have not disproved.** Dismissal is the assertion that the reviewer is factually wrong about this code, and making it because the verdict is inconvenient is the one abuse of this section that would be worse than stopping. If you cannot point at the repository, the diff or a CI log, you do not have the proof, and it is an escalation. The third case above is not an exception to this, because a review that never assessed the change carries no finding for the rule to bite on. What the rule forbids absolutely is reading a finding you dislike as a non-finding: a review that reports findings is never the third case, however weak they are.
- **Never push an empty or no-op commit to shake the verdict loose.** It pollutes the history of a change that did not need it, and rung 2 or 4 does the same job honestly.
- **Where the helper has no rung at all** — no re-run, no re-request, no dismissal — the capability is absent on this forge and *that* is the escalation. Say which subcommands you looked for, per the empty-value rule in Step 0.

Record the clearing in the decision ledger either way: which rung worked, and the evidence the finding was wrong.

### Serialize the merge — one run lands at a time

Step 9 merges per run, independently. With two runs in flight both change requests go green against the base they were cut from, both merge, and **the second lands on a tree its pipeline never evaluated.** The base check above finds that afterwards; this is what stops it happening.

The property worth buying is the merge queue's: every change is built and tested against the exact tree it will land on, one at a time. Read `merge_claim_label` from `skill-env.sh` to find out whether this machine has to provide it:

- **Empty** — this forge serializes merges itself, so take no claim and go straight to the merge below. That is the ordinary answer where merge trains are in force, not a missing capability, and it follows the empty-value rule in Step 0: an empty value means absent here, never go and guess.
- **Set** — the run provides the property itself, with the sequence below. The value names a **git ref namespace** rather than a forge label; the key keeps its name because it is the seam the empty case above turns on.

**`~/.claude/scripts/merge-claim.sh` owns the mechanism. Run its `help` and read the subcommands off it** rather than assuming a name, which is the rule the forge helpers already follow. Two refs, each with exactly one job:

- `refs/claims/<ns>/q/<epoch>-<pr>` — **one per run that is ready to merge.** It carries the order, so the run that asked first goes first and its wait is bounded by the work ahead of it.
- `refs/claims/<ns>/holder` — **one fixed name, so creating it is an atomic compare-and-swap.** This is the mutex, and its value is the holder's **queue entry sha** rather than the holder's head.

**The holder is keyed on the queue entry because a run's head moves and the entry's does not.** Step 3 below fetches the base, merges it and pushes, so by the time step 6 releases, the head is not what it was at step 1. Keying the mutex on the head therefore stranded it on every contended run: the release lease was computed against a value that had moved, the push was refused, the mutex stayed held, and release reported success. So **`acquire` and `release` take no sha at all** — they derive it from the entry. A value the caller cannot supply is a value the caller cannot supply wrongly.

**One invariant carries the rest: a live holder always has its own queue entry.** `acquire` refuses without one, `release` drops the holder before the entry, and `prune` never drops a holder's entry without dropping its ref in the same pass. That is what makes a holder ref matching no entry genuinely abandoned, and therefore safe to clear with no age gate.

**A ref push with an empty `--force-with-lease` means *this ref must not exist*, and the server answers that atomically.** That is the whole reason this is a ref and not a forge label. A label is read back through a filtered index, and measured against this forge that index lagged a write by **1.3, 2.7 and 6.4 seconds** while reporting a *released* label for a further 1.9 to 3.0 — so reading the claim free against one already taken was ordinary, two runs took it at once, and one squash-merged onto a tree its pipeline never evaluated. `git ls-remote` is not an index, and it costs one round trip where the label listing cost `1 + 2N`.

**A plain push is not a mutex, and this is the one detail to not simplify away.** Measured against this forge: a contender whose sha **descends** from the holder's takes the ref by fast-forward and the push returns `0`. The empty lease is what refuses it, and `tests/check-merge-claim.py` drives exactly that case, because a lease-less version passes every other assertion and is not a mutex at all.

1. **Join the queue, wait your turn, then take the mutex.**

   **A run joins only once it is ready to merge** — green, reviewed, every thread clear. That is what keeps a change request still under review out of the queue altogether, so a slow one can never block a ready one. `merge-claim.sh enqueue` creates this run's entry, or hands back the place it already holds, and reports its position and the queue depth.

   **If this run is not first, wait on the queue and record the wait on the `claim` item**, so the page says where the run is rather than looking stalled:
   ```bash
   ~/.claude/scripts/run-checklist.py tick <items>.json \
     'claim=in-flight:2nd of 4 in the merge queue' --publish
   ```
   Re-read the queue each poll and tick the position as it improves. **The position only ever improves**, because entries ahead of this one only ever leave — which is the property a label could not provide at all. A label carries no order, so arrival time did not matter and a ready change request starved: one waited roughly **40 minutes behind five successive holders**, handed straight from one run to the next with no gap a 60-second poll could observe, and others waited 52, 88, 89, 106 and 116 minutes against a pipeline of about two.

   **Then `merge-claim.sh acquire` once this run is first.** It refuses unless this change request is at the head of the queue **and** the holder ref does not exist, and the two refusals are distinguishable: one names the change request ahead, the other says another run holds the mutex. Exit `0` means the mutex is held by this change request — **the write is the answer and nothing is read back for it**, which is the second thing the label could not do. Tick `claim=done`.

   **That item is the only way to say this, and it is why it exists.** Every other move leads to the same place: `merge=in-flight` is refused while `basecheck` is pending, `basecheck` is legitimately pending here because step 2's deciding read happens *under* a mutex this run does not yet hold, and a note on a `pending` item leaves the page reading `stalled` — an alarm on a run following this sequence exactly. So `claim` is deliberately outside the base-check gate, and ticking it in flight relaxes nothing: `merge`, `apply` and `ready` stay refused until `basecheck` clears. It is also outside `reconcile`'s derived items, because the queue is a ref none of its four sources reports — so the blocker a run writes here survives every poll instead of being replaced by *nothing; the gates are clear*.

   The item is seeded by `--claim`, which the fix skills pass when `merge_claim_label` is non-empty. **Where it is empty there is no item and nothing to tick**, which is the same answer as the empty-value bullet above: that forge serializes merges itself, so this whole sequence is skipped.
2. **Account for what landed, now, under the mutex**, per the subsection above. That subsection runs early for a held run, which never reaches this sequence — on a merging run the read that counts is this one, because it is the only one nothing can land underneath. Tick `basecheck` from *this* read. **Redo the read, and pay the agent only for commits no earlier round covered** — those after the `through <sha>` the `basecheck` note records. Read the merge base fresh, as the subsection requires: a queue re-entry that brings new commits then gates those commits alone through the third part, and one that re-reads the same pair counts zero. **A zero count here leaves a `done` item `done`** with its note, and never re-ticks it `skipped`, because that note is the record that the pair was covered.
3. **Fetch the default branch, merge it into this branch, and push.** This is the step that makes the tested tree the landing tree. **Where step 2's count was zero, the tested tree already is the landing tree** — nothing has landed since this branch was cut, so the merge is already up to date, there is **nothing to push** and no pipeline to wait for. Say so in one line and continue at step 5. Zero is the ordinary reading on a repository with one run in flight rather than an exception, which is what makes this the path most runs take. **Step 4's verdict read is still owed**, and it says how it is discharged without a push. **Where step 2 produced a finding, that merge and its push have already happened** — the base check pushes before it routes, because `fix-feedback` anchors only to the pushed head. Re-read step 2's count on the way back rather than assuming: a base that moved again while the round was worked needs this step, and one that did not reads zero and takes the sentence above.
4. **Re-read the verdict — and, where step 3 pushed, wait for that push's own pipeline to go green with it.** The two halves come apart, and only the wait is conditional. **The verdict read is owed on every path through this sequence**, a zero count included: a reviewer can report between step 2 and the merge whether or not anything was pushed, so where nothing was pushed it is discharged by a plain status call rather than by a pipeline wait. Never drop it along with the push, and never arm a `Monitor` on a pipeline no push started — the watcher answers from the original push's already-green checks, so it does not hang, it reports stale state and looks correct. **Where step 3 did push**, wait for that pipeline with a `Monitor` as at Step 5. The push you just made re-triggers the reviewer, so that wait has two exit conditions and the second is easy to lose: a green pipeline is not consent, and a blocking verdict arriving from this push is **routed by *A blocking verdict is a problem to clear* above**, whichever of its three cases applies. Do not name a destination here: a verdict that blocks on a finding goes to Step 6 branch 1, and one that assessed nothing at all — a skip, a budget abort, a reviewer that could not read the diff, all of which a merge commit can provoke — has no finding for `fix-feedback` to work with and takes the ladder instead. Either way the read that counts is the one taken **in this step**, after step 2 and in the last call before the merge; *Re-read the verdict here, as late as possible* above is not satisfied by having run earlier in the run.
5. **Re-read the holding, then merge directly and immediately.** The re-read is what makes the hold real rather than assumed: this sequence has been waiting on a whole pipeline, which is long enough for another run to have pruned the holder ref as orphaned.

   `merge-claim.sh queue` reports every entry with the holder marked, so one read answers both halves — that this change request still holds the mutex, and that nothing has been enqueued ahead of it. Proceed only where this change request is the marked holder. Stop and report otherwise, naming what holds it instead.

   **Exclusivity is structural here rather than something to confirm**, which is the difference from the label this replaced. A label could only answer *do I still carry it*, which is satisfied for **every** holder in a tie — so two runs both confirmed and both merged. One fixed ref name cannot be held twice.
6. **Delete the source branch (9a), then release** with `merge-claim.sh release`. It drops the holder ref only when this run still holds it, and drops this run's queue entry, and **releasing twice is safe** — so release on the way out of a failure too, or the next run in this repository waits on a mutex nobody holds.

   **Read its exit status.** A release that holds the mutex and cannot drop it exits non-zero and says so, which is the one outcome that wedges every later merge in this repository. Treating it as released is how one refused push becomes an indefinite stall, because nothing downstream re-reads the holder to notice. Retry it; if it still refuses, say which change request holds the mutex and that it needs clearing by hand.

**Leaving the merge gate releases both, and re-joining goes to the back of the queue.** Any route out of this sequence that returns to review — a blocking verdict from step 4, a base-check finding from step 2, a `pause` — calls `release` first and `enqueue` again on the way back. The reason is head-of-line blocking: a change request working through a review round is not ready to merge, so holding its place would stop every ready change request behind it, which is the one way a queue is worse than no queue. This also closes the hazard that was flagged and never ticketed, where a routed finding held the claim through a whole review round against the TTL.

Six things about the mutex, each of which has a way of being got wrong:

- **A local lock file would not do.** It serializes runs on one machine, and these runs happen on the home Mac, the work box and the Pi. A ref is free, crosses machines, needs no forge API and no plan, and `ls-remote` reads it in one round trip.
- **The check-then-set race is gone, and that is a change from the label.** Two runs can no longer both take the mutex: the holder is one fixed ref name and an empty lease is a server-side compare-and-swap, so exactly one push creates it. What is left is the ordering question, and the queue answers that with a key each run computes identically from one strongly-consistent read.
- **A queue entry says when it was taken and never that its holder is alive.** That residual is unchanged. The TTL below covers a claim a killed session left behind, and the converse has no cover at all: a run holding the mutex legitimately for an hour is indistinguishable from one that died holding it, except by reading its change request. Say which one you are looking at when you report either.
- **A stale entry must expire rather than wedge the repository, and the TTL has to exceed the longest legitimate hold.** The hold spans the base check, a merge, a push and a **whole pipeline**, which on a slow repository is comfortably over an hour, so the threshold is **three hours**. `merge-claim.sh prune` drops entries past it and drops a holder ref matching no live entry, which is the state a killed session leaves and the one no age check on the queue can reach. **Never prune on age alone where the change request is still live**: read the holder's change request first and leave it alone while its pipeline is running. A read that *fails* is not an empty queue either — `merge-claim.sh` refuses to act on a queue it could not read, rather than treating the silence as nothing to protect. Where its change request reads merged or closed, prune it whatever its age — that is a strong signal rather than a guess, and it is the case that used to stall every later merge for the full three hours. Say in the report that you pruned one, which change request held it, and how old it was.
- **On an infrastructure change the mutex wraps Step 8 as well.** Take it before the apply and hold it through the whole apply-then-merge sequence, because the apply is the landing and a second run applying in between is the same defect one layer down. Step 8's ordering is unchanged: the apply still goes first — and `basecheck` gates the apply as well as the merge, so step 2's read happens before it.
- **A ref is invisible in the forge's own interface.** That is mostly a feature: it triggers no pipeline and clutters no change request. It does mean a wedged queue is diagnosed with `merge-claim.sh queue` rather than by looking at a label, so name that command when you report a wait or a prune.

Check `require_human_approval` first. When it is true, a review bot's approval **is not sufficient** — wait for at least one human approver. The user driving this run counts as a human; other bots do not. This is the one gate autonomy never waives, and it is the reason this skill is safe to leave running.

- **Infrastructure repos** (the Step 8 gate applied): merge **directly**. Never enable auto-merge here — auto-merge fires the instant the pipeline is green and can beat the apply, merging a plan that was never applied.
- **Where the merge mutex was taken**: merge **directly** too, in step 5 above. Auto-merge is wrong here for the same reason by a different route — it fires on the forge's own schedule, which cannot be sequenced from outside, so the mutex could be released while the merge had not happened yet.
- **Everywhere else**: enable auto-merge (squash). This is what "as soon as possible but only as soon as appropriate" means in practice — the forge merges the moment its own conditions are met, with no polling and no race. Note what it needs before relying on it: the helper's own usage text requires auto-merge enabled on the repository **and** at least one required check or review on the base branch, so where either is absent this is not a path and the direct merge is.

Then keep watching until the state is actually `merged`. Auto-merge can be cancelled by a failing pipeline or a new push, so arming it is not the same as it having happened.

**A refused arming is not a refused merge**, and the two have different recoveries one call apart. Conflating them is what left this case uncovered: the clause below is about the merge call, and nothing covered the arming call in front of it. Where the forge answers that auto-merge is not allowed on this repository, the third bullet is not a path here at all — and **the fallback is the direct merge, never a retry**, because the answer is a repository setting rather than a transient state, so the same call refuses identically every time however long you wait. Take the direct merge and say in one line that auto-merge was unavailable, rather than reporting a failure.

**Falling back to the direct merge does not relax any gate.** Auto-merge is partly safe because the forge re-checks its own conditions at the moment it fires; a direct merge has no such re-check, and the late verdict read in this step is what substitutes for it. So re-read the verdict and the open threads in the last call before merging directly, exactly as *Re-read the verdict here, as late as possible* requires, and `require_human_approval` outranks all of it unchanged. The third branch is another route to the same gate, never licence to merge eagerly.

If the merge is refused, report the exact blocker. Rebase if the forge says the branch is behind; surface anything else.

### 9a. Delete the source branch

Once the state reads back as `merged`, delete the branch from the remote:

```bash
git push "$DEFAULT_REMOTE" --delete "$BRANCH_NAME"
```

**This is part of merging, not tidying up afterwards.** A merged branch left on the remote is not cosmetic. `wtclean` decides a worktree is finished by its branch's upstream being **gone**, and that is its only signal — so a surviving remote branch means the worktree, the local branch and the whole checkout sit there indefinitely, and the user ends up pruning by hand the thing the run was supposed to finish. Observed exactly that way: three merged change requests, three branches still on the remote, and `wtc -y` reporting nothing to remove.

Five rules:

- **Only after the merged state has been read back.** Never alongside arming auto-merge, and never on a refused, cancelled or still-pending merge. Until the merge actually lands, that branch is the only copy of the work.
- **Already gone is the goal, not a failure.** The forge may have done it first — a change request here is opened with its remove-source-branch flag set where the forge has one, and a repository may carry its own delete-on-merge setting. `remote ref does not exist` means the job is done; report it that way rather than as an error.
- **Only this run's own branch.** Never the default branch, never a branch belonging to another change request, never a branch this run did not push. Rule 6's one-branch scope covers the delete exactly as it covers the push.
- **In a stack, one member's branch is the next member's base.** Delete it only once no open change request targets it. Where one still does, retarget that change request at the default branch first: some forges do that themselves when a base branch is deleted and some leave the dependent change request pointing at nothing, and *some* is not a thing to rely on. Step 10 merges in order, so in the normal case the successor has already merged or been retargeted by the time this runs.
- **The worktree you are standing in is not yours to remove here.** Deleting the remote branch is what lets `wtclean` see it; **Step 10d** then runs that cleanup from the main working tree, where the finished worktree is no longer the one under your feet. Never remove it from inside it.

**A human who merges mid-run leaves the same branch behind.** Where Step 4b finds the change request already merged by somebody else, delete the source branch the same way, under the same five rules.

**On `--merge false` nothing is deleted**, because nothing was merged. Say in the Step 11 report that the branch stays until whoever merges it deletes it — and where the forge has no per-change-request flag for this, name its repository-level delete-on-merge setting as the fix, so the user changes one setting once rather than deleting a branch per change request.

Then go to **Step 10b**. The merge is not the end of the run: the change has not reached anything yet, and the local checkout still holds the worktree and branch it was built on — Step 10d reclaims those once the deploy question is settled.

## Step 10: Several Merge Requests, In Order

When the work splits across more than one MR:

**Name them so the relationship is obvious at a glance.** Share a prefix and lead with an ordinal:

```
dylan/PLAT-3535/01-add-registry-loader
dylan/PLAT-3535/02-migrate-call-sites
dylan/PLAT-3535/03-delete-legacy-path
```

A reader scanning the branch list must be able to tell these three belong together, and in what order, without opening any of them. Cross-link them in each description: what it depends on, and what depends on it.

**Arm them in order, and as early as possible.** The run checklist is the record of the order: seed it with `--stack` — a stage per member carrying its branch, its merge request and which member it follows, with `reconcile --stage <id>` and the watcher's `--stage` writing each member's own items — and `tick` refuses `merge@N` while `merge@N-1` is open. Mirror the order and each MR's dependencies into `~/.claude/autopilot/<run>/stack.json` too, because `pause` reads it as a fallback, but **the page wins wherever the two disagree**. Before that flag existed the order lived only in `stack.json`, which nothing published and nobody read, so the page described one member and said nothing about the rest. **That path is outside the repository on purpose:** the machine-wide ignore file covers only `**/.claude/settings.local.json`, so an in-repo `.claude/autopilot/` file shows up as untracked in `git status` and a run that stages broadly can commit it. It also sits beside the pause state, so a resumed run finds both kinds of run state in one place. Then:

- Only the head of the stack is eligible to merge. Take it through Steps 6–9 normally.
- **A member joins the merge queue in its own turn, and never before its predecessor has merged.** One entry and one mutex per member, taken and released around that member's own merge, so the stack holds it for as long as it is landing something and no longer. A member waiting on its predecessor is **not** in the queue, for the same reason a change request under review is not: its place would block every ready change request behind it. Each member also answers to its own `basecheck`, because each lands on a different base — the one its predecessor just made.
- For each successor, arm a watcher on its predecessor's merge state. When that fires: rebase the successor onto the updated target, let its pipeline re-run, and only then take it through the merge gate.
- **Never arm auto-merge on an MR whose predecessor has not merged.** Auto-merge fires on the forge's conditions, which do not know about your ordering, so arming early merges things in the wrong order.

**A member in another repository is a stage with its own `slug` and `path`, and three things above change for it.**

- **It is cut from its own repository's default branch and is never rebased onto its predecessor.** There is no shared base to rebase onto. Its order is the `after` the page records — `merge@N-1` by default, or `--run merge@N:after=verify@N-1` when it needs the predecessor deployed rather than merged.
- **Its claim, its base check and its commit reads are its own repository's.** `claim@N` and `basecheck@N` are already one per stage. Run `merge-claim.sh` from that stage's `path`, against that repository's remote, and count `basecheck@N` against that repository's default branch. Run the rest of the Step 9 base check there too: the test suite from that `path`, and the base-tip `git rev-parse` and both `--diff-filter=A` diffs as `git -C <path>`. Run the Step 2 and Step 4 tree reads after the commit (`git status --porcelain --untracked-files=all`, `git show --name-only`) as `git -C <path>` as well. Without `-C`, every one of them reads the session's own repository. Where that repository's forge serializes merges itself, tick `claim@N=skipped:<reason>`.
- **Its watcher takes its own forge slug and path.** Pass that stage's `owner/name` and number, `--stage N`, and `--repo` set to its `path`. `reconcile --stage N` falls back to the stage's `path` when `--repo` is absent.

The principle: a step is armed the instant its precondition is genuinely satisfied, and not one moment before. Waiting longer wastes the user's time; arming earlier breaks the ordering.

**`--merge false` applies to the whole stack, not just its head.** Take every MR to green and reviewed, cross-linked and in order, then leave all of them open and unarmed. **No member applies**, either: Step 8 is held for the whole stack on the same reasoning it is held for a single change, so the hand-over names every unapplied plan rather than only the head's. A stack is exactly where this is easiest to get wrong: merging the head "to unblock the rest" is still a merge the user asked you not to make, and it is the one that cannot be undone.

## Step 10b: Verify the Deploy

Runs once the change has actually landed on the default branch — by merge, or by a `--branch default` run's push. Skip it when Step 0b established that nothing deploys.

**The rule that carries this whole step: verify the new revision, not that something succeeded.** Every subtle post-merge failure has the same shape — something went green, about the wrong commit. A default-branch pipeline that passed for the commit before yours. A rollout that reported success because the manifest never changed. A GitOps application sitting Healthy on the revision it synced an hour ago. A mutable image tag that let the workload restart onto the same old image. Every one of those is indistinguishable from a good deploy if you are standing one step back from it.

So **every check is tied to the commit that landed.** Resolve that SHA once, and make each check answer *is this SHA what is now running* rather than *did a job pass*. Where a signal cannot be tied back to the SHA, say so and treat the result as unverified — not as confirmation.

Arm a `Monitor` in the turn the merge confirms. Never a sleep loop, never an in-turn poll, exactly as Step 5. Poll remote APIs no faster than every 60 seconds and bound the watch with the budget from Step 0b. **Every terminal state emits a line** — same reason as Step 5: a watch that only speaks on success is indistinguishable from a watch that died. Step 5's four rules about failure apply here unchanged, and the first two matter more on this watch than on that one: a failed poll emits rather than being swallowed by `|| true`, and the script is smoke-tested with a single pass before it is armed. A deploy watch that went silent because a tool is missing reports no deploy at all, which this step is required to treat as unverified rather than as success.

**Step 5's rule about the monitor's working directory applies here too, and it bites harder on this watch than on that one: Step 10d follows it.** This is the watcher most likely to still be alive when the worktree is reclaimed, so take the same `cd` to a path outside every repository, pass every file by absolute path, and pass `--repo` where the watch syncs a checklist — the `cd` otherwise points `reconcile` at the wrong repository and it says nothing about it.

Five terminal states, and the difference between the last three is most of this step's value:

| State | What it means | What to do |
|---|---|---|
| **Confirmed** | The signal names the commit that landed, and the target is healthy | Report it in the ping with the evidence, not just the word |
| **Failed** | The deploy ran and did not work — pipeline red, rollout stuck, workload not becoming ready, image pull failing, apply errored | **Ping immediately** with what failed and where to look |
| **Waiting on a human** | The deploy is gated: a protected environment, a manual job, an approval step | Ping with what to click. This is not a failure and must not be reported as one |
| **Cannot observe** | No access to the signal — no cluster context, no token, no VPN, or Step 0b recorded the path as unknown | Ping saying the change is merged and the deploy is **unverified**, naming the check a human should run |
| **Timed out** | The budget expired with no terminal answer | As cannot-observe: merged, unverified, and say how long you waited |

**Never report a deploy as successful because you could not watch it fail.** Cannot-observe and timed-out are not success. Collapsing either into "done" is the single outcome that makes this step worse than not having it, because the user stops checking on the strength of something that was never established.

### Never remediate — warn

A failed deploy gets a ping and nothing else.

- **No rollback, no revert, no re-deploy.** Reverting a merge is itself a production change, with its own blast radius, decided by something that has just demonstrated it does not understand the current state.
- **Never re-run a deploy job.** Step 7's retry classification is about CI jobs, which are expected to be idempotent. A deploy job is not, and a half-applied deploy run a second time can do what neither run would have done alone.
- **Never touch the runtime.** No restarting or deleting workloads, no scaling, no editing a live manifest, no forcing a sync.
- **Do gather evidence thoroughly**, since that is the part that actually helps: the failing job's log, the workload's recent events, the controller's sync status. The specifics go in the Step 11 report; the diagnosis goes in the ping.

### In a stack

Verify after **each** merge, not only after the last one. Every merge to the default branch fires its own deploy, so an intermediate failure is a real failure. **If an intermediate deploy fails, stop the stack** — do not merge the next change onto a default branch that is currently broken — and say that is why you stopped.

## Step 10c: Run the Deploy Yourself

Step 0b established whether a command is what makes this change take effect. If one is, and this session can reach the target, **run it.**

Do not end a run by handing the user a block of commands they could have watched you execute. This is the most common way an unattended run fails at being unattended, and the shape of the failure is particular: everything hard is already done, the report reads like completion, and the user discovers at the bottom that they have been given homework by something which had the credentials, the access and the authority to do the job. A merge is irreversible and this skill performs it without asking. A scripted, idempotent deploy is almost always *less* consequential than the merge that preceded it, so stopping short of it is backwards.

Run it when all of these hold, which is the normal case:

- Step 0b identified the command, and a read-only probe showed this session can reach the target.
- It is the repository's own documented deploy path, not one you composed for the occasion.
- It is idempotent, or this is its first run.
- It destroys nothing beyond what this change replaces.

Then verify per Step 10b, and report what you **ran** rather than what they should run.

**Ask first only for the specific hazards**: a step that interrupts other people, a one-way data migration, anything that spends money, or a target the change request never mentioned. **Ask with `AskUserQuestion` and wait for the answer.** This used to say to ask by pinging, which was incoherent — a notification cannot carry a yes, so the run either stalled on an answer that had nowhere to arrive or pushed on having merely announced itself. Say exactly what you intend to run, inside the question. Never hand over the commands and call it a hand-off.

**Report the side effects, because they are the part the diff does not show.** A restarted service and what it dropped, a cache cleared, a window where something was unavailable. "Restarted the server; no sessions were live" is the sentence that makes a deploy auditable.

If the command fails, that is Step 10b's **failed** state: gather the evidence, ping, and change nothing else. Never remediate.

## Step 10d: Reclaim the Local Checkout

**Runs only when `--merge` resolved true and the merge actually landed.** Nothing merged means nothing to reclaim: skip it in silence on `--merge false`, on a refused merge, and on a `--branch default` run that never had a change request.

The merge deleted the source branch from the remote (Step 9a), which is the signal `wtclean` reads — but reading it is somebody's job, and leaving it to the user means the worktree, the local branch and the checkout sit there until they next think to look. So the run finishes the job it started, in two parts.

**First leave the worktree**, by calling the `ExitWorktree` tool with `action: "keep"`. It is often a *deferred* tool with no loaded schema, so load it with `ToolSearch({query: "select:ExitWorktree"})` first — otherwise the call fails validation and the step looks unreachable all over again. Then run the cleanup from where that puts you:

```bash
zsh -ic 'freshen'
```

`freshen` pulls the default branch up to date and then runs `wtclean --no-fetch -y`, which removes every worktree whose branch is gone from the remote and deletes the merged local branches. A branch that was never pushed and is not in the default branch is left alone, so work in progress is never collected. **The sweep is not gated on the pull**, so a pull that refuses still leaves the worktree reclaimed — it used to be a link in the same `&&` chain, and a dirty main checkout therefore skipped it entirely. **Nor is the default-branch catch-up**: the alias falls back to `git merge --ff-only`, gated on HEAD being the default branch, so a refused pull no longer leaves the branch behind either. The gate is what keeps it silent when `freshen` is run from inside a worktree, where that merge is not a fast-forward.

Five things here are load-bearing, and four of them are easy to get wrong:

- **`ExitWorktree` with `action: "keep"` is the only route out, and `cd` is not an alternative.** `wtclean` deliberately skips the worktree you are standing in — and on this run that is precisely the finished one. A `--branch new` run is inside that worktree here by construction, and a worktree-isolated session cannot shell its way out: measured from inside one, **every** `zsh -ic '…'` is refused, not only a `cd "$(git …)"` form but a payload naming neither `cd` nor `git`. Since `freshen` is an interactive-only alias, that leaves no Bash route to it at all. A bare `cd <main root>` is accepted and still does not help, because the harness resets the working directory back to the worktree once the command returns, so it never persists. The exit settles both halves at once: it lifts the isolation *and* returns the session to the directory it launched from, which is why the command above needs no `cd` and no path.
- **`keep` removes nothing, and it is the required action rather than the cautious one.** The worktree was created by `git worktree add` and entered by path, so `ExitWorktree` will not remove it whatever you pass — and `keep` is also the only correct action on a worktree a session created with the tool. The directory and the branch are left for `wtclean` to judge on its own signal, so a worktree still holding unmerged work is never destroyed here. **This step is the instruction to make that call.** `ExitWorktree`'s own guidance not to call it proactively is about not volunteering an exit mid-task; a step that requires it has already asked, so do not hesitate over it and do not put it back to the user.
- **`freshen` is an interactive alias, so a plain `zsh -c` cannot see it.** `zsh -c 'freshen'` exits with `command not found`; it needs `zsh -ic` so the rc that defines it is read. An interactive zsh with no tty also prints `can't change option: zle` to stderr — that is noise, not a failure, and it is not worth suppressing the whole stream to hide.
- **The old path is gone, so nothing may read from it afterwards.** If this run worked in a worktree, that worktree is what `wtclean` removes. The exit has already moved the session, so the surviving hazard is a later step reaching back: never re-enter that worktree, and do not read a file from it for the rest of the run. Confirm the exit landed outside the finished worktree rather than assuming it landed at the repository root — `ExitWorktree` returns the session to wherever it launched from, and any directory in the main checkout is all `freshen` needs. On a run that never had a worktree — the Step 2-FALLBACK branch checkout — `ExitWorktree` is a documented no-op and the session is already outside, so the sequence is safe to follow unconditionally.
- **It never fails the run.** A dirty worktree, a shell without the alias, a `freshen` that is not defined on this machine: report what happened in one line and go to Step 11. The change is already merged, so nothing here is on the critical path.

**Two failure modes can still need something from you, so reach for these before reporting a failure.** `freshen` is `pull --rebase`, then a gated `--ff-only` catch-up, then `wtclean`, and each part fails independently — the alias no longer lets one take the others down with it, which is what leaves these two as the whole remainder.

- **The pull half still refuses when the *main* checkout has any unstaged change, and that is now noise rather than work** — `cannot pull with rebase: You have unstaged changes`, two error lines printed *above* a sweep that ran anyway and above a `Fast-forward` from the catch-up behind them. On a repo whose `vscode/settings.json` is symlinked into it that dirty file is the *normal* state, because the editor writes UI changes back as a tracked diff, so this fires on an ordinary run and it is never the run's change. Do not commit it, do not stash it: it is the user's. **Read the sweep's own summary line and the catch-up's, rather than `freshen`'s exit status**, because the worktree, the branch and the default branch are what this step is for — `1 worktree(s) removed` beside a `Fast-forward` is a complete success however loud the two lines above them are. **The branch count on that line is worth reading now and was not before**: the worktree pass deleted the branch and incremented nothing, so the number was `0` on every run of this step until that was fixed. `1 worktree(s) removed, 1 branch(es) deleted` is the shape to expect here, because Step 9a deleted the branch on the remote and the sweep reads that as gone. A `0` beside a removed worktree now means the branch was **kept** rather than that the count is broken — the sweep saw it as neither gone from the remote nor contained in the default branch, which on this path is worth one line in the summary rather than a retry. **Nothing is left to run by hand on this path.** The instruction here used to be one `git merge --ff-only origin/<default>`, and the alias now performs exactly that, gated on HEAD being the default branch so that running it from a worktree stays quiet. The catch-up does still refuse in two cases and neither is yours to resolve: a local default branch carrying commits of its own, and an incoming commit that would overwrite the dirty file. Name which one it was and leave it. **Never reach for the old three-part fallback**, which also ran `git fetch origin --prune` and `wtclean --no-fetch -y` by hand: `freshen` does both of those itself now. `update`'s fetch is the first thing in the chain and completes before the pull refuses, so the remote-tracking refs are already current when the sweep reads them — which is why the sweep is correct rather than merely reached. A hand-run sweep that drops that prune is the trap: `_wt_upstream_state` reports `gone` only when the remote ref is absent, so stale refs make it report *not gone* and the sweep says `0 worktree(s) removed` while the finished worktree and its branch both stay.
- **`wtclean` cannot remove a worktree whose submodules were ever initialised** — `fatal: working trees containing submodules cannot be moved or removed`, and it aborts the whole sweep rather than skipping that one. `git submodule deinit --all -f` does **not** clear it: the gitlink stays in the worktree's index, so `git worktree remove` keeps refusing even with the submodule directory empty. The way out is `rm -rf <worktree>` then `git worktree prune` then `git branch -D <branch>` — but **only after confirming the work actually landed**, by grepping `git log origin/<default>` for the commit rather than trusting the merge reply. Anything that runs the repo's own installer or build inside the worktree can cause this, so expect it on a run that verified its change by executing it.

**Report what it reclaimed, not that it ran.** "Removed 2 finished worktrees and their branches; main up to date" is the useful line; "ran cleanup" is not. Where it removed nothing, say so — on a run whose branch never had a worktree that is the correct and common outcome.

## Step 11: Close the Loop and Ping

When the MR merges, when a `--branch default` run has pushed, or when you stop for any reason:

1. **Record it where the work lives — on every ticket the change covers, not just the one in the title.** Comment the MR URL and what shipped — **not the decision ledger**, which belongs in the description fold and must not be duplicated as a wall of text on the ticket as well. Anything noteworthy beyond those two is a line, not a section. A `--branch default` run has no MR, so record the pushed commit SHA and its forge URL instead. Work you deliberately did not do becomes its own ticket, linked back — never a buried bullet in a closing comment.

   **The covered list comes from the items file's `ticket` field**, which Step 4b wrote with every identifier in it. Read it from there rather than from this context, which may have been compacted since. One identifier is the ordinary case and this step then reads exactly as it always did.

   **For each covered ticket, read its state and its attachments, and check whether the integration got there first.** That integration is asynchronous, so a ticket unlinked on the first read may link a moment later — read it again before concluding it was missed. Where the merge request's URL is absent, attach it by hand and move that ticket's state yourself.

   **Then name in the report which tickets the integration linked and which this run linked by hand.** That claim comes from what this run did, never from reading the ticket back: **an attachment carries no provenance** — measured here, where one ticket's integration-made attachment and another's hand-made one were identical in every field the API returns, same title and same url, with nothing marking which was which. So the only question a ticket can answer is *is this URL present*, and the only thing that knows *who put it there* is the run.
2. **Attach the diagram only if Step 8b did not.** Normally it did, and this is one line saying where the link already is. The attach moved to **Step 8b**, before the merge, because `changes-diagram` derives its base from a branch and a working tree that Steps 9a and 10d both destroy. Two cases arrive here instead:

   - **A `--diagram true` amendment landed after Step 8b had passed.** The amendment table commits to honouring it even on a merged request, so honour it.
   - **A `--branch default` run.** The fix skill drew it; carry its link into the report and the ticket comment, since there is no description to append to.

   **On a run that has already merged, the base has to be supplied, and only one recipe is sound.** `changes-diagram` Step 2 documents it: the base is the merge commit's parent *and* the working tree has to be moved to the merge commit, because that skill reads the after-side of every diff from disk rather than from a ref. **Never improvise `<sha>~1..<sha>`** — a range satisfies `git diff` and is silently rejected by the `git show` that reads the before-side, so every file renders as added and the page is confidently wrong instead of absent. Append the link exactly as Step 8b does, bare, and let nothing here fail the run.
3. **Refresh the decision record — this is its last write, not its first.** The fold went into the description the moment the ledger had an entry, and has been rewritten at every boundary where it grew, so what this step owes is the entries from Steps 9 and 10: the verdict cleared at Step 9, the apply, a deploy signal that did not prove what it was meant to. **Has the ledger grown since the last write?** No means say so in one line and move on. Yes means one edit, replacing the existing fold whole. On a run whose first decision came after the last boundary, there is no fold yet and this is the first publish — which is the only case left where the record reaches a request that has already merged, and it is the case this step cannot help. An empty ledger publishes nothing and ticks `ledger=skipped:no unreviewed calls`. **Never post it as a comment**: if the description edit fails, say so in one line and carry the ledger in the report instead.
4. **Close the checklist.** One last `tick --publish`, against the identity recorded at the first publish so the link the user has open is the link that changes. Every item ends `done` or `skipped` **with a reason** — the renderer refuses a `skipped` item that carries none, and an item left `pending` on a finished run is the run telling the user it dropped something, which is exactly what the page is for. It should print `complete`; anything else names what the run did not finish.
5. **Ping the user.** Invoke the `ping` skill with the `Skill` tool. This is the **closing** ping — Step 0d already sent the opening one and armed the session, and Step 4b already carried the merge request's link, so this is a report rather than an announcement or the first the user hears of the change request. It is the only message the user is guaranteed to read, so it carries what happened and whether anything is needed — a ping that says "done" wastes it. **It carries Step 10b's verdict in Step 10b's own words**: deployed and verified, deploy failed, waiting on a human, or merged and unverified. "Merged" alone is the one word that reads as finished while leaving out whether the change is actually running. **A `--branch default` run says so in the ping**: the change is on the default branch, unreviewed, and already live. That is what the user chose, and it is also the single fact most worth knowing on a phone. **A run that held an infrastructure apply says that**, and on such a run it outranks everything else in the message: the plan is reviewed and not applied, applying it is theirs, and the change request looks finished while no infrastructure has moved.
6. **Name any signal that did not prove what it was meant to.** Where Step 0b's reading of the deploy path did not match what Step 10b actually observed, say so in the report in one line — the path you expected, the path it took, and which check turned out not to answer *is this SHA running*. A signal that looks authoritative and is not is the thing most likely to make the next run report a deploy it never saw, so it is worth naming even on a run that ended confirmed.

### When to stop and ping instead of continuing

Escalate — ping with a level of `question` or `blocked`, saying precisely what you need — when:

- A thread needs a product or policy decision the code cannot settle.
- An infrastructure apply failed, or would destroy something.
- **The deploy failed, or could not be verified** (Step 10b). A change that merged and did not come up is the most urgent thing this skill can discover, and it is never something to fix unattended.
- A merge conflict needs judgment about intent rather than mechanics.
- The same thread has reopened `--max-rounds` times.
- A fix would require changing a repository this run cannot reach.
- A test fails for a reason you cannot explain, and retrying has not settled it.
- `require_human_approval` is true and no human has approved after the pipeline has been green for a long time.

**Three of those are a question now, not an end.** Where you need one decision and the run could carry straight on with the answer — a product or policy call from a thread, a merge conflict whose intent is unclear, an apply that *would* destroy something — raise an `AskUserQuestion` and wait, per **Asking mid-run**. An answer given in thirty seconds from a phone beats a run that stopped and has to be restarted from a cold session.

**The rest genuinely end the run**, because asking does not help: a failed deploy, a failed apply, a test failing for a reason nobody can explain, a thread that has reopened `--max-rounds` times, a repository this run cannot reach. Each of those needs the user to *look* at something rather than choose between two options, and a question pretending otherwise stalls on a worse surface than a ping. Ping and stop. `require_human_approval` with nobody having approved yet is neither — it is a wait, and Step 9 governs it.

Stopping and asking are both reserved for this list. Everything else — surprising test failures, undecidable details, awkward trade-offs — gets the most defensible option, recorded, and the run continues.

## Important Rules

1. **Never hold the turn open.** Every wait is a `Monitor`, never a sleep or a poll loop. Several of these runs may be live at once, and each one that blocks costs the user a session.
2. **Never yield with nothing armed.** The inverse of Rule 1, and strictly worse because it is silent: a turn that ends with nothing running looks identical to a turn that ends having handed work off. Before ending a turn, confirm something will cause the next one — a running workflow, a `Monitor`, a scheduled wakeup. The run checklist's *waiting on* column is the query, and the page states "nothing armed" outright when no item is in flight. With an empty queue and budget intact, do the next item in this turn rather than announcing it. When the queue is empty because everything left is blocked, say which items are blocked and on what, then pause — silence must never be ambiguous between working and stopped.
3. **The approval gate is never waived.** When `require_human_approval` is true, a bot approval alone does not merge. Everything else in this skill is a judgment call; this one is not.
4. **Never blind-retry a failing job.** Read the log and classify it first. Twice the same way is a real failure.
5. **Comments before CI.** Always.
6. **This run owns exactly one branch** (or one named stack) — including when that branch is the default one. Never force-push, never amend a pushed commit, never act on a merge request this run did not open.
7. **Never override the fix skill's flags — but always honour an amendment.** `--merge` and `--max-rounds` are this skill's; every other flag was decided before this skill was reached, `--branch` included, and automation is what this skill adds rather than a second opinion on what the change should be. The one thing that does change a flag mid-run is the user saying so with `/autopilot <flags>`, and that is not an override, it is an instruction. When one arrives, change only what they named and leave the rest at its current run value. **Budget pressure is not grounds to downgrade a flag either**, and it needs saying separately because it is the override that feels like prudence rather than disobedience: everything above reads as a warning against forming a second opinion on the change, and the run that broke this had no opinion about the change at all — it was trying to be careful with the window. A flag names what the user wants done; the budget decides **when** that happens, never **whether**. If the window cannot cover the work the flags name, pause and resume per Step 0c, and never silently buy a cheaper version of what was asked for. One run spent `--one-shot` where `--quick-description false` named the full panel, then killed two review swarms citing a quota it had misread; both reached the user as work they had asked for and not received.
8. **Capture every decision you made alone at the time you made it, and publish it while the change request is still open.** The capture is a line in the local ledger; the publication is a collapsed fold in the description, written as soon as the request and the first entry both exist and rewritten whenever the ledger grows. A record that lands after the merge has been delivered to nobody, which is why `tick` refuses `merge` with the `ledger` item still pending. Never a comment, on the change request or on a thread. The record is what replaces the conversation, so it carries the reasoning and nothing about the process that produced it — see **The decision record** for what earns an entry and the budget it has to fit in.
9. **No comments in the code.** Autonomy does not relax it.
10. **An empty config value means the capability is absent, not that you should guess at it.** Never substitute a name you saw in an example for one the machine did not supply.
11. **The merge is not the finish line, and "merged" is not "deployed".** Step 0b works out how the change reaches production and Step 10b confirms it got there, tied to the commit that landed rather than to a job going green. Unverified is a reportable outcome — **never** upgrade cannot-observe or timed-out into success.
12. **Nothing reaches the first unattended step with the phone unarmed.** A ping is the only thing that writes `armed_at`, and an unarmed session is silent through every permission prompt, question and failure in the run. On a hand-off a fix skill has already sent it at its own Step 0; on a direct invocation and on a mid-run amendment, Step 0d sends it. Exactly one of them does, and a run where neither did is a run nobody can reach. Pinging only at the end arms the session at the exact moment it stops mattering.
13. **Pause on purpose; never run out mid-flight.** Read the quota from the `claude-usage` cache at step boundaries, never from the API, and pause at 90% of the tightest **window** meter the file carries. Journal the step, the next action and the ledger as you go, so the pause costs one write. **A window meter gates the run — one whose `group` is `session` or `weekly`, derived from the file rather than named here** — and `scoped:*` and `spend` are the user's to manage, never a reason to stop. **Never raise a question whose subject is a quota reading**, whichever meter it came from; that half is not negotiable and is the one this rule was written for, and Step 0c's *At a gate you are already stopped at* is its only carve-out. **Where the file carries no window meter, say so in one line and carry on ungated** — this rule named `session` alone until six runs found that this account's cache has no such meter, so the gate read nothing and silently passed on every check of every run.
14. **Never hand the user a command you can run yourself.** If Step 0b found the deploy and this session can reach the target, Step 10c runs it. A run that finishes with a block of commands for the user to paste has failed at the one thing it was for, and it fails in the worst way — looking finished. The same goes for anything else in reach: pulling a repo, restarting a service, installing a file on a box you already have access to, and reclaiming the worktree and branch the merge just finished with (**Step 10d**).
15. **A broken deploy is warned about, never fixed.** No rollback, no revert, no re-run of a deploy job, no touching the runtime. Gather the evidence, ping immediately, and stop. An unattended agent reverting production at 2am is worse than a bad deploy somebody has been told about.
16. **Push the merge request's link the moment it exists.** Step 4b pings with the URL in the same batch that opens it, and Step 0d carries it instead on a run where it was already open. Never leave it to a turn-end notification: the hook appends a link only to a body that already **named** a merge request, and that body is a model's summary of a turn whose headline was something else, so an unmentioned merge request is simply never delivered. Pinging only at the merge hands over the link at the one moment it is no longer worth opening.
17. **A published page is linked bare.** A label and the URL on their own line, and nothing after it — never a clause naming what the page contains, who can see it, or that it updates as the run goes. Step 4b's plan link, Step 4b's checklist link and Step 8b's diagram link are all this, and so is any link added here later. Whoever reads a trailing clause is either the user, who wrote the run that produced the page, or a reviewer, who opens the link rather than reading about it. Two of them were wrong as well as redundant: the checklist clause restated the page's own heading, and the diagram's "private" note is false on a store that publishes public. **The fix skills' plan gate is the same rule in the chat** — the message before the approval question carries the URL and nothing else — and it is theirs to keep, not this skill's.
18. **One swarm at a time.** Run every swarm the flags name — Rule 7 and **Step 4**'s flag checkpoint both require it, and this rule is not permission to skip one — but run them **one after another**, with each swarm's completion notification as the trigger for the next. Several correctly-sized swarms running together are not correctly sized: `review-code` and `changes-description` each size a fleet against the diff in front of them and neither can see the other, and Step 0c's quota reading happens at a step boundary, where it cannot see spend already committed to agents in flight — so the window is gone before the next boundary arrives to notice. **In a stack (Step 10) the limit is one swarm across the whole stack**, not one per merge request, and that is where it broke: a run launched the review and the full description panel for two merge requests at once, roughly 72 agents, and spent about a quarter of a session window in five minutes. It did that immediately after being caught skipping swarms altogether, which is the thing to watch for in yourself here — the over-correction was a second defect, not the fix for the first. **A directory-scoped variant is not a swarm the flags named.** Where the harness lists scoped copies of `review-code` or `changes-description` — this repo ships one per profile, and a worktree puts its own path in front of them — and tells the run to invoke each variant whose directory the changes touch, that is one swarm multiplied by the variant count rather than several the flags asked for. Decline the variants and run the unscoped skill once. This rule's first clause does not reach that case and must not be read as reaching it: skipping a scoped copy is not skipping a swarm. The user-level `CLAUDE.md` carries the mechanism.
19. **A missing credential is a question, never a puzzle.** The moment a command fails for an expired or absent login you can name, stop and run **The re-auth gate**: say which credential and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask `Have you reauthenticated?` with `Yes` and `No`. Never derive a way around it, never try a second credential path or another account, never switch the verification off or quietly downgrade it to one that needs no credential. A recorded fallback — the borrowed dependency tree, the provider-free harness — is allowed *after* the gate has fired and has its ceiling reported; an invented one never is. The cost asymmetry is the whole argument: telling the user at the first failure costs one notification they can act on, and discovering it forty minutes later costs everything in between plus a worse answer than the one they would have given.
