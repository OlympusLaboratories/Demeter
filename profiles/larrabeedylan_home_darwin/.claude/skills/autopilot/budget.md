## Step 0c: Know the Budget, and Plan to Pause

A run of this skill can outlive a 5-hour quota window. Running out mid-flight is not a graceful stop: swarms, watchers and in-flight subagents are left wherever they were, and nothing records what the run was doing. So the budget is something to watch, and pausing is a step this skill performs on purpose rather than something that happens to it.

### Reading the quota — one script for every provider the run uses

```bash
~/.claude/scripts/quota.py read claude
```

**Read `claude,codex` when a Codex review is the next step or is running.** Codex reviews when `--review` names it, or when `--review` is a plain `true` and `skill-env.sh get review_provider` answers with it. At any other time the run uses only Claude, so a full Codex window is no reason to stop.

The script prints one line for each meter, with its provider, its `group`, the percentage **used** and the reset time. Then it prints one decision line:

| Decision line | Meaning |
|---|---|
| `pause: <provider> <group> <percent>` | A window is at 90% or more. A `return` line follows: the time to come back, or `none`. |
| `carry on: …` | Every window it read is below 90%. |
| `no window meter` | There is nothing to decide on. The lines above it say why. |

- **Never call a usage endpoint yourself, and never start `codex` to ask it.** The request limits are **per account**, and every editor window and every open session shares them. The script uses the reading that the `claude-usage` and `codex-usage` extensions already share. It asks the provider only when that reading is old, at most once every two minutes on this computer, so it also answers with the editor closed. Those extensions own their cache folders: never write there, and never take a `usage.lock`.
- **A `no reading` line names a provider that did not answer, and a `these numbers are … old` line gives the age of the ones it used.** Say either in one line, and let the decision line stand. The other provider's windows still gate the run. When the script itself is not on this machine, say in one line that the run has no budget gate until `install.sh` runs again, and carry on.
- **A review that stopped on a usage limit is a reading too.** That is exit `5` from `run-codex.js`, or a workflow whose agents failed on a limit. Read again with `--new`, which ignores any reading older than a few seconds, then pause. Where the answer is still `carry on`, the limit is not a window and nothing refills it: name it, and take the ping-and-stop half of `pause`.

**The decision comes from the tightest *window* meter across those providers, derived rather than named.** A window meter is one whose `group` is `session` or `weekly` — the windows that refill — and the gate takes the highest `percent` among those present, since that is the one that runs out first. `scoped:*` and `spend` are **not** window meters and are never the gate: a `scoped:<Model>` meter at 100% is why your agents are suddenly failing while the window reads healthy, which is worth knowing when something breaks and is not a number to police. Never turn one of those two into a reason to stop, and never into a question.

**Key on `group`, never on a list of ids, because the ids differ between plans and the written-down list was wrong.** Step 0c read `session` by name for most of this skill's life, and six separate runs filed the same defect: **this account's cache carries no `session` meter at all.** Measured seven times across one day, and then settled at the source rather than inferred from the cache — `/api/oauth/usage` returns a `limits` array holding exactly `weekly_all` and `weekly_scoped`, with no `session` kind in it and the legacy `five_hour` field `null`. So the absence was upstream rather than a stale file or a dropped mapping, and a gate keyed on the id found nothing to read, could not satisfy *90% or more*, and silently took the carry-on row on every check of every run. **It was not permanent, and that is the argument for deriving rather than naming**: four days later the same cache carried `session` and `weekly` and had dropped `scoped:Fable` and `spend`, so an id-keyed gate would have been dead one week and alive the next with nothing recording the difference. Keying on `group` reads whichever window exists, and on a cache carrying two it reads the tighter.

**When the reading carries no window meter at all, say so in one line and carry on ungated.** Name the ids that *are* present — `no window meter in the reading (scoped:Fable, spend); no budget gate on this turn` — and say it once rather than at every boundary afterwards. This is the one reading with no action attached, and the line is the whole of its value: an absent meter degrades to *below the floor*, which is indistinguishable from a comfortable budget, so without the line a run that was never protected looks exactly like one that never needed to be. Never read the absence as a healthy value, and never invent a gate out of `scoped:*` or `spend` to fill the hole — `spend` in particular carries no limit to be a percentage of on a plan with uncapped usage credits, so its `percent` reads `0` however much has been spent.

**Two things about that example and that line, each a way the reading goes wrong.** The ids in it carry **no window group**, which is what makes it an example of this row at all — an illustration naming `weekly` would be a reading that must take the *pause* row, since `weekly`'s group is `weekly`, and a run matching its own three ids against it would stop gating on the one account where the gate is most needed. And **the reading is still re-taken at every step boundary**, exactly as the rows above it are: this row describes a reading rather than a latch, so a window meter that appears in a later read gates normally from then on. A provider that did not answer satisfies this row too, and so does an answer whose only meter is `spend`. Both repair themselves on a later reading, which a run that had stopped reading would never see.

**Name the provider and the meter with every percentage you quote.** `62%` is not a reading; `claude weekly 62%` is. The status bar draws one chip per meter, so an unlabelled number is one nobody can check against it — including you, a step later.

**These are the numbers the two usage extensions display**, so if yours disagree, check that you are comparing the same meter of the same provider.

### When to pause

Check at **step boundaries**, and before a review starts. The script answers from a shared reading, so it is cheap enough to run often, and a step boundary is where pausing is safe anyway.

| Reading | Action |
|---|---|
| The tightest window meter at **90% used or more** | Pause. Invoke the `pause` skill. |
| The tightest window meter below 90% | Carry on. Nothing else in the reading is a pause trigger. |
| **No window meter present at all** | Say so in one line, naming the ids that are, and carry on. There is no gate on this run. |
| Below the floor, parked on a watcher | Do nothing, except to re-arm a watcher that expired. A parked run spends only those turns; wall-clock is not the thing being budgeted. |

**90% is a floor, not a suggestion, and "I am nearly finished" does not raise it.** The pause itself costs tokens — stopping watchers, flushing state, writing the file, sending the ping — so the threshold exists to leave enough window to perform it. A run that pushes past the floor because the merge is two minutes away is the run that cannot pause cleanly when those two minutes turn out to be twenty. **The margin is sized to afford the pause, never to stay clear of the limit.** It was 15% of the window and is now 10%: with usage credits enabled an overrun is absorbed rather than fatal, so the only thing the floor still has to buy is the time to stop the watchers and write the state file. Move it deliberately if that stops being true, and never restore 85 as though it were a typo.

**A window meter is the only thing this decision reads. `scoped:*` and `spend` are not the run's business at all.** Do not weigh them, do not pause on them, do not mention them as a reason to stop, and above all **never raise a question whose subject is a quota reading, whichever meter it came from** — a run that stops to consult the user about the budget has invented a gate out of a number it was not asked to police. **The one carve-out is *At a gate you are already stopped at* below**, which adds a budget line to a question the run was going to ask anyway; that is a precondition rather than permission, and it is the only route by which a reading reaches the user at all. Observed exactly that way: a run read `weekly 85%`, decided a review swarm was too expensive to launch without consent, and stalled with an approved change request one step from the merge while the user was mid-task. **That prohibition is unchanged in force and it was never about which meter.** What it forbids is asking, and downgrading work a flag already named because a reading looks expensive — Rule 7 owns the second half. The table above is this skill's own decision and its only two actions are *pause* and *carry on*, neither of which is a question. So reading the weekly window as the gate where no session window exists is not the failure that paragraph records; putting a reading to the user is, whichever meter it came from.

**The floor exists because the pause itself must stay affordable**, and that reasoning is window-agnostic: stopping the watchers and writing the state file costs the same whichever window is running out, and 10% of a weekly window comfortably covers it. If a limit genuinely runs out past the floor, the platform stops the run and that is the signal — pre-empting it beyond the floor is not this skill's job.

**A `weekly`-group pause pings and stops; it never arms a return.** `pause` arms an automatic return only against a `session`-group window, because that one refills in hours. A weekly window can be six days from its reset — measured on this plan — so an armed return there is not a pause but an abandonment with a timer on it, and whether to park work that long is the user's call rather than this skill's. `quota.py` prints `return none` when any window at the floor is a weekly one. Say which provider and which window the pause was taken on, so the ping says whether anything is coming back. See that skill.
<!-- profile-only: home -->

**A pause leaves the merge queue unless an infrastructure apply has run, and this gate is what made that reachable.** While the gate read a meter this account does not have it never fired, so no budget pause ever happened and a parked run holding the mutex cost nothing. Now a run inside *Serialize the merge* can pause on `weekly`, and that sequence holds the mutex across the base check, the merge, the push and a whole pipeline. **`pause` Step 2 owns the release and its exception**, before the state file is written and guarded on `merge_claim_label` being set; do not restate the mechanism here, because a second copy of it is a second copy to get wrong.
<!-- end profile-only -->

### Journal as you go, so the pause is affordable

The usual moment to pause is the moment there is least budget to do it with, and a half-written state file reads as resumable while being useless. So do not compose it from scratch at the end. **Append to the pause state at every step boundary** — one small write, exactly as the decision ledger is already appended to as decisions happen. Four fields are enough to keep current:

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

## Next

Go back to the step you were in. At the start of a run, that is Step 0d in `~/.claude/skills/autopilot/setup.md`.
