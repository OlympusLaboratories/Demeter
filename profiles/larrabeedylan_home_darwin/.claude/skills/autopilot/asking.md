### Asking mid-run

The premise this skill was written on was that from the commit onwards there is nobody to ask. That is no longer true. Remote Control is armed when the session starts, Step 0d arms the notifications, and `notify.py` fires on `PreToolUse` for `AskUserQuestion` — so a question raised mid-run lights up the user's phone and can be answered from it, as can a permission prompt. **Asking is a real option now, and in a few places it is the right one.**

It is still not the default. A question **stalls the run** until somebody answers it, and the user may be asleep, in a meeting or at dinner — the thing that makes autopilot worth having is that it finishes. So most calls still get the most defensible option and a ledger line. Ask where getting it wrong is the expensive outcome, not where the answer would merely be interesting:

- **Anything irreversible or chargeable.** The Step 10c hazards: a step that interrupts other people, a one-way data migration, anything that spends money, a target the change request never mentioned.
- **A fork where both ways are defensible and one is expensive to undo.** A ledger entry explains a wrong turn; it does not undo one.
- **A decision from the Step 11 escalation list that the run could act on immediately** — a product or policy call, a merge conflict whose intent is unclear. Asking keeps the run alive where stopping would have killed it.

**The budget is never one of them, and neither is a flag the user already set.** Those are the two that look like judgment calls and are not. A quota reading is decided by Step 0c's table, whose only two answers are *pause* and *carry on* — asking the user whether to spend their own remaining quota hands back a decision this skill has already made, and it stalls a run that was handed over precisely so it would not need them. A flag belongs to whoever set it: `--review true` means the swarm runs, and noticing that it is expensive is not grounds to put it to a vote (Rule 7).

**A `mise trust` inside the run's worktree is never a question either.** When a command fails with `Config files in <path> are not trusted` and `<path>` is inside the run's worktree, run `mise trust <path>` and rerun the command. The fix skills already trust the worktree root's config before the dependency install.

Three rules keep the ask usable from a phone rather than theatrical:

- **The question has to stand alone.** It is read on a lock screen and answered in an app, with no diff, no terminal and no scrollback. An option that says "as discussed above", names a file the user would have to open, or needs two paragraphs of context weighed against each other is unanswerable. Restate what is needed inside the question and keep each option to a line. **A question that waits for the user to do something is the exception**: print its steps in the chat first, then ask with one short line that names the action and says that the steps are in the chat.
- **Ask before starting, never halfway through.** A question raised once an apply has begun or a migration is part-done has nothing useful to offer either answer.
- **Never ping alongside it, with exactly one exception.** The hook already notifies on the question itself — `notify.py` sends the question's own text as the notification body, and does so on an unarmed session, so the question is its own push. A `ping` on top is the same message twice, and the second one trains the user to stop reading both. **The re-auth gate is the exception**, and nothing else is: every other question here is answered from a lock screen in thirty seconds, while a re-auth is answered by physically reaching a machine and running a command. That is worth waking the user twice for, and the ping is the copy that survives in the thread, with the command in it, after the question has been answered and gone.

**A question that was asked and answered earns no ledger entry.** That decision was the user's, made on the record, in the session. The ledger is for the calls made alone.

**Never ask and then proceed as though it had been answered.** If the question is worth the stall it is worth the wait; if it is not worth the stall, decide it and record it.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
