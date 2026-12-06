# autopilot: a flag arriving late

Read from **Amending a run in flight**. The four rules there govern every row; `--merge true`, `--merge false` and `--autopilot false` stay in `SKILL.md`.

| Flag | Arriving late | What to do |
|---|---|---|
| `--max-rounds N` | any time | Applies to rounds from here. A run already past the new cap escalates at the next round rather than retroactively. |
| `--diagram true` | any time | Generate and attach it now if the code has settled, otherwise at Step 8b as usual. If the merge request is already merged, publish it anyway and put the link in the ticket and the report — a diagram is still worth having after the fact, and `changes-diagram` Step 2 documents the base to use once the branch is gone. |
| `--diagram false` | any time | Skip the Step 8b attach. Never delete one already attached. |
| `--review true` | before the merge | Run the swarm now against what is pushed (Step 5b), and feed its confirmed findings through `fix-feedback` as a fresh round. This is the amendment most likely to arrive with `--merge false` beside it, and the pair means *hold on, let me see it reviewed first*. |
| `--review false` | before the merge | Stop starting new swarm rounds. Never discard findings already posted to the merge request — they are the reviewer's now. |
| `--quick-description false` | after the description exists | The user wants the thorough version. Re-run `changes-description` with no flag — the full panel, which yields the turn until it reports — and replace the description on the merge request, then **re-append the decision fold**, which the replacement drops. |
| `--quick-description true` | after the description exists | A no-op. Nobody wants a hand-written rewrite of text a panel already produced; say so in one line. |
| `--branch new` | before the push | This is the fix skill's own escalation path and it is always available: cut the branch, move the commits, if any (its "escalating after work has already started" step), and carry on. |
| `--branch default` | once a feature branch exists | Refuse, in one line. Escalation is one-way within a run, and the commits live on a branch created for a reason. |
| `--autopilot true` | on a run that had it off | Engage from Step 2: commit if needed, push, and carry on as normal. **Check the notifications first** (Step 0d) and arm them if `armed_at` is absent — a fix run armed at its own Step 0 whatever `--autopilot` said, so on that route this is a confirmation; on work that was never a fix-skill run, nothing has armed them. |
