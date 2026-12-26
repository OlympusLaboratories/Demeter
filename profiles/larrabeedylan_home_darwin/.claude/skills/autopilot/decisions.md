### The decision record

An unattended run makes calls a reviewer never got to weigh in on, and those calls have to survive the run.

**So capture and publication are separate, and they happen at different times for different reasons.**

**Capture as you go, locally.** The instant you make a call nobody reviewed, append one line to a ledger in the session scratchpad — not to the forge. Writing it at the moment is not a style preference: a ledger reconstructed at the end of a two-hour run is reconstructed from memory, and the entries it invents are indistinguishable from the ones it remembers. Nothing about this is visible to anybody yet.

<!-- profile-only: home -->
**A problem this change does not fix is not a ledger entry.** Note it by `filing.md` beside this file, in the review and pipeline rounds too, and Step 11 files it.

<!-- end profile-only -->
**Publish into the description as soon as there is anything to publish, and keep it current.** The fold lives at the **end of the change request description**, inside a collapsed `<details>`. It goes in the moment **both** of its preconditions hold — the change request exists and the ledger has its first entry — and it is rewritten at the step boundary after the ledger has **grown** since the last write. That is one question asked at a point the run already stops at: *has the ledger grown since the fold was last written?* No means nothing happens; yes means one edit.

**Step 4b is the earliest and the only free one.** The description exists from Step 3 and reaches the forge at Step 4b, so entries already in the ledger go in the **same edit** as the `**Plan:**` and `**Run checklist:**` lines, at no extra round trip. **Step 11.3 is the last refresh, not the publication** — it catches the decisions made in Steps 9 and 10, and on a run whose first decision came after the last boundary it is also the first publish.

**Refreshing replaces the fold; it never appends a second one.** Find the `<details>` whose `<summary>` begins `Relevant Decisions (` and replace it whole; append only when there is none. Match that **prefix** rather than the full summary, because the count moves on every refresh. That makes the write idempotent by construction, which matters most on a resumed run: `unpause` no longer has to remember whether the fold was published to avoid duplicating it.

**The fold is always last in the description.** Step 8b's `**Diagram:**` line goes **above** it when one is already there, rather than after it. Two edits that both append to the same description need one of them to own the final position, and this is the one that grows. The requirements block of a `--spec` run is a second `<details>` in the same description: it stays straight after the description text, above both, and no refresh of this fold touches it.

**An entry that has been published is never removed.** The eight-entry ceiling below is a signal the filter was not applied, so apply the filter to each entry **as it enters the ledger** and fix an over-long fold going forward. Re-filtering on a refresh would delete a line a reviewer has already read, which is worse than a fold one entry too long.

**The merge tick is gated on this item, so the record cannot be skipped quietly.** `run-checklist.py tick` refuses to put `merge` or `ready` in flight or done while the paired `ledger` item is still `pending`. Both ways through fit in the same command as the tick they unblock — `ledger=done` once the fold is published, or `ledger=skipped:<reason>` for the empty ledger Step 11.4 has to tick anyway.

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

**A regenerated description loses the fold.** If a `--quick-description false` amendment re-runs `changes-description` and replaces the description, write the fold back afterwards from the ledger, which is still on disk. The ledger is the source of truth; the fold is a rendering of it, which is why a lost fold is recoverable and a lost ledger is not. **It loses the plan link and the run checklist's link the same way**, and those are worse because nothing later re-adds them: put both Step 4b lines back in the same edit, from `plan_page` and the url in the items file. **The requirements block goes too**: put it back straight after the new text, unchanged, from `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, or from the description being replaced when that file is gone.

**On a `--branch default` run there is no description**, so the ledger goes into the Step 11 report and the ticket comment instead — same filter, same budget, same bullets, minus the fold, since there is nothing to collapse it inside.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
