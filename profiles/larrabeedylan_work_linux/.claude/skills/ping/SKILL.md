---
name: ping
description: Send the user a deliberate push notification on their phone, carrying what this session is working on and what it needs from them. Use when the user says ping me, ping me when you're done, ping me if anything comes up, let me know when that finishes, let me know if you get stuck, tell me when you need something, notify me, text me — or invokes /ping. Also used by other skills that need to hand a status update, a question, a blocker or a finished run to the user while they are away from the terminal.
---

# Ping — Tell the User Something, On Their Phone

Send one notification to the user's phone through the configured transport. The point is not that a message arrives — it is that the user can read it on a lock screen and know, without opening a laptop, **what this session was doing** and **whether it needs them**. A ping that says "done" wastes the only sentence you get.

The transport (and its credentials) live in `~/.claude/scripts/notify-send.sh` and `~/.claude/notify.json`. Never name or assume a transport in anything you write — say "your phone" if you have to say anything at all.

**Parameter:** `$ARGUMENTS` — an optional level word, an optional threshold (`--info` or `--warn`), plus an optional note about what to say. All three may be absent.

## Step 0: Is This a Switch-Off?

If `$ARGUMENTS` is `off`, `quiet`, `disarm` or `mute`, on its own, the user is switching this session's notifications off rather than asking for a message. Run this and stop — **send nothing**:

```bash
SESSION="${CLAUDE_CODE_SESSION_ID:-${CLAUDE_SESSION_ID:-}}"
if [ -n "$SESSION" ]; then
  "$HOME/.claude/hooks/notify.py" --disarm "$SESSION"
else
  echo "no session id — nothing to disarm"
fi
```

Then report in one line that this session will not notify again until the next ping, and that its threshold is cleared with it. Sending a notification on this path would be precisely backwards: the user is at the keyboard telling you they are at the keyboard.

Everything below is for an actual ping.

## Step 1: Pick the Level

Take the level from `$ARGUMENTS` if it names one. Otherwise infer it from the state of the session.

| Word in `$ARGUMENTS` | Level | Use when |
|---|---|---|
| `done`, `finished`, `complete` | `done` | The run is over and finished: merged, pushed, or committed. Nothing is blocking. |
| `ready`, `held`, `yield` | `ready` | The run is over and holds a ready change request for the user, unmerged. |
| `paused`, `pause`, `parked` | `paused` | A run parked itself on a nearly spent quota window and comes back by itself. Nothing is needed. |
| `question`, `decide`, `ask` | `question` | A decision is needed before the work can go on. |
| `blocked`, `permission`, `auth` | `permission` | Needs permission, a credential, a login, or access. |
| `progress`, `status`, `update` | `progress` | A status update part-way through a long run; work continues. |
| `failed`, `error`, `broke` | `failure` | Something broke and will not be fixed without intervention. |

**Default: `stop`.** Use it when `$ARGUMENTS` names no level and the situation does not clearly point at one.

**`done` and `ready` close a run, so never infer them.** Only a word in `$ARGUMENTS` or a calling skill picks one, once, for the run's last ping. News part-way through a run is `progress`. Only the `pause` skill sends `paused`, for a pause that arms its own return.

Whatever in `$ARGUMENTS` is not a level word or a threshold is a note from the user about what they want said. Fold it into the body; it does not replace the context.

### The threshold

A session's **threshold** decides which notifications reach the phone once the session is armed. `off` is the exception: it silences a session whether or not it is armed. It is stored beside `armed_at`. The level stays the kind of one message.

| Threshold | What reaches the phone |
|---|---|
| `info` | Everything: finished turns, idle prompts, progress, questions, permission prompts and failures. |
| `warn` | Only `question`, `permission`, `failure`, a run's closing `done` or `ready`, and a quota pause's `paused`. A finished turn, an idle prompt and a `stop` or `progress` ping are dropped. |
| `off` | Nothing, questions and permission prompts included. `notify.py --silence` sets it for a fix run at `--ping off`. A ping that passes `--threshold` turns it back on, and `/ping off` returns it to an unarmed session, where questions and permission prompts notify again. |

`--info` or `--warn` in `$ARGUMENTS` sets it: pass `--threshold info` or `--threshold warn` in Step 3. A bare `/ping` in a session not yet armed stores `warn`. A bare `/ping` in an armed session keeps the threshold the session has. A session armed before thresholds existed has none, and behaves as `info`.

**Two pings always send, at either threshold:** the ping that arms the session, and a ping that passes `--threshold`. Both append every tracked run checklist URL the body lacks. Every other ping obeys the stored threshold. At `warn`, `notify.py` does not send a `stop` or `progress` ping: it prints `not sent: <level> is below this session's warn threshold` and exits 0. A `question`, `permission`, `failure`, `done`, `ready` or `paused` ping always sends. At `off`, every ping without `--threshold` prints `not sent: this session's notifications are off` and exits 0.

**At `warn`, "ping me when you're done" still reports the finish**, because that ping goes out at `done`. The turns that end before it do not reach the phone. Say so in the Step 4 line.

## Step 2: Write the Message

The title is `<repo> <short label>` — the same shape the automatic notifications use: `demeter finished`, `ingestion needs a decision`, `billing-api failed`.

The body is **one to three sentences, and never more than 75 words**. That is a hard budget, not a style note. It must answer both of these:

1. What was this session working on?
2. What does it need from the user — or does it need nothing?

Take the context from the session, never from imagination. If the work cannot be described in 75 words, that is a signal the line is too vague, not that the budget is too small. Only the first ~140 characters reach a lock screen, so put the answer first and the detail second.

**A change request gets its full URL, never just its number.** Write it into the body yourself when you know it. As a backstop, `notify.py --ping` appends this session's change request when the body names one and carries no change-request URL, preferring the current branch's and never offering a closed or merged one. `PR #10` is unopenable from a lock screen. The same goes for a ticket, a pipeline or a published artifact: if the message names a thing behind a link, the bare URL goes in the body. A file path is the exception: it opens nothing on a phone, so name it without one. On the ping that arms the session, and on a ping that passes `--threshold`, it also appends each tracked run checklist URL the body lacks.

**A change request's link goes out when the request is created, not when a turn happens to mention it.** A skill that creates a change request sends a `progress` ping in the same tool-call batch, with the URL in the body; `autopilot` does that at Step 4b in `~/.claude/skills/autopilot/open.md`. At `warn` that ping is not sent. The run checklist links the change request, and the checklist URL went out on the run's first ping.

**Never paste your chat response into the body.** A turn's closing message is written for someone reading a terminal with the diff in front of them — it has headings, tables, file links and backticks, none of which survive a notification, and it is routinely twenty times the budget. Write the line from scratch, for someone holding a phone who cannot see any of that.

Before sending, count. If the body is over 75 words, cut it rather than sending it long — drop the detail and keep the outcome and the ask, in that order. These are the things to cut first, in order: file paths and counts, tool and library names, anything about how the work was done, and every clause that would still be true if the work had gone differently.

### Worked examples

Finished a run (`done`):

```
Bad:   Done!
Bad:   Task complete. Let me know if you need anything else.
Good:  Migrated the 14 cron jobs to the new scheduler; tests green. Nothing needed — review when you're back.
```

Held for the user (`ready`):

```
Bad:   Ready.
Good:  Scheduler migration is green and reviewed, held unmerged as you asked. Merging it is yours when you've looked.
```

Hit a decision (`question`):

```
Bad:   I have a question for you.
Good:  Reindexing meter_reads: the backfill either locks the table for ~8min or runs online over 2h. Need you to pick before I start.
```

Blocked on access (`permission`):

```
Bad:   Blocked.
Bad:   Encountered an issue while attempting to proceed.
Good:  Can't push the release branch — the forge token expired. Need a fresh one in ~/.secrets to finish.
```

Mid-run update (`progress`):

```
Bad:   Still working.
Good:  3 of 7 services migrated, no failures so far. Nothing needed; next check-in when it's done or breaks.
```

Notice what the good ones share: a concrete noun from the actual work, and an explicit sentence about what is or is not required of the user.

## Step 3: Send It

One command. It resolves the context, sends, and arms the session:

```bash
"$HOME/.claude/hooks/notify.py" --ping --level done --title 'demeter finished' --body - <<'BODY'
Migrated the 14 cron jobs to the new scheduler; tests green. Nothing needed — review when you're back.
BODY
```

Take `--level` from Step 1's Level column, never the word from `$ARGUMENTS`, and the title and body from Step 2. Add `--threshold info` or `--threshold warn` when `$ARGUMENTS` carried `--info` or `--warn`, or when the calling skill passed a threshold. **The body goes on stdin, never in the argument list**, and the heredoc is quoted (`<<'BODY'`) so the shell expands nothing inside it. Keep the title short and free of quotes.

**A worktree-isolated session refuses that command whenever the body mentions `git`, and then the file form is the one that works.** Write the body with the Write tool and redirect it in:

```bash
"$HOME/.claude/hooks/notify.py" --ping --level progress --title 'demeter pushed' --body - < <scratchpad>/ping-body.txt
```

Both forms are equally correct; a fix run inside its worktree names `git` often, so expect to need the file form there.

What it does for you, so do not rebuild it:

- **Every field resolves through the hook**: the repository name (or the machine's `host_label` outside a checkout), this session's chat title, the branch, and the change request URL. A session with no title yet costs a few seconds on the first call while one is generated.
- **It lands in this session's existing notification thread**, or sends unthreaded when there is none yet. It leaves `last_sent` and `last_kind`, which the hook owns, untouched.
- **It arms the session on the success path only**, whether or not the transport returned a thread id. A failed send leaves `armed_at` unwritten.
- **It applies the threshold.** On a ping that neither arms the session nor passes `--threshold`, a level below the stored threshold is not sent: it prints `not sent: …`, exits 0 and writes nothing.
- **It refuses a level it does not know.** A `--level` outside the Level column exits 2, prints the usage line with every level, and sends nothing.

It exits non-zero and prints the sender's own stderr when the send fails. It takes the session id from the environment; `--session <id>` overrides that, and should not be needed.

## What a Ping Opts Into

Sending the message is half of what this skill does. The other half is **arming the session**: `armed_at` in the session state is what switches the automatic `notify.py` notifications on for this session and nothing else.

Automatic notifications are off by default in every session, because a hook that fires on every long turn across a dozen sessions stops being read. Asking for a ping is the gesture that says "I am walking away from this one".

What that means in practice:

- **Before any ping**, only a question, a permission prompt or a turn end that leaves a published plan unasked notifies, because `notify_when_blocked` is on by default. Every other event logs `skip: session not armed` and sends nothing. A session a fix run silenced at `--ping off` sends nothing at all.
- **After a ping**, that session notifies on the events its config enables and its threshold lets through. At `info` that is finishing a turn, going idle, needing permission, needing a decision and failing. At `warn` it is only needing permission, needing a decision and failing, plus a skill's closing `done` or `ready` ping and a quota pause's `paused` ping. No turn-length floor applies, because the user already said they are not at the keyboard.
- **Arming persists until the user switches it off.** It is a latch, not a timer. Only `/ping off` clears it (Step 0), and the threshold with it, and a fix run at `--ping off` replaces it with the `off` threshold. Nothing else does — not the next prompt, not `back`, not time passing, not the session going idle.
- **Arming is per-session, never global.** Three sessions running and a ping from one of them opts in only that one. The global override is `away`, which is a different gesture with different semantics — it notifies for everything everywhere.

**Never infer that the user has come back.** A prompt arriving is not evidence they are at the keyboard for the rest of the run, and a wrong guess silences the session exactly when they rely on it. The latch is the user's to clear, never this skill's and never the hook's.

A ping is therefore never only a message. Sending one commits this session to notifying the user until they say stop, which is another reason the body has to say what the session is doing: it is the first of a series, not a one-off.

## Answering From the Phone

Remote Control, not this skill, lets the user answer a prompt from their phone. Every session normally connects at startup (`remoteControlAtStartup`), but this skill can neither start the connection nor read its state.

- **Never claim the session is answerable from the phone.**
- **Never put "run `/remote-control`" in a ping.** The user cannot see the terminal it would be typed in.
- **`/ping off` disconnects nothing.** It stops the notifications; the user toggles the connection with `/remote-control`.

## Step 4: Say What Happened

Report in chat, in one line: the level, the threshold, and that it went out. A `not sent` line is not a failure: say the session's threshold is `warn` and that `/ping --info` changes it. For `notifications are off`, say a fix run turned this session's notifications off, and that `/ping --warn` or `/ping --info` turns them back on. At `warn`, say that finished turns and progress will not reach the phone, and that a closing `done` or `ready` ping will. If the send failed, print the exact stderr `notify.py --ping` passed through from the sender — do not paraphrase it and do not swallow it. If it warned that it resolved no session id, say so too: the message went out but the session is **not** armed, so nothing after it will notify. That warning means `CLAUDE_CODE_SESSION_ID` and `CLAUDE_SESSION_ID` were both empty. A ping the user never receives is worse than an error, because they will keep waiting for it.

## When Another Skill Calls You

Other skills reach this one through the `Skill` tool rather than by re-implementing the send. When they do:

- **The calling skill supplies the context.** It knows what it was doing; this skill does not. Pass the level and a body that already answers "what about, and what's needed" — for example `/ping blocked the review pipeline needs a manual approval on the deploy stage`.
- **A ping that needs the user names `question`, `blocked` or `failed`.** At `warn` a `stop` or `progress` ping is not sent, so a calling skill that names no level loses its message.
- **A run's closing ping names `done` or `ready`**, and both send at either threshold. A skill sends one of them once, at the end of the run.
- **A pause that arms its own return names `paused`**, which sends at either threshold.
- **A run at `--ping off` calls this skill not at all**, and never passes `off` to it: Step 0 reads a lone `off` as a disarm. The run silenced its session with `notify.py --silence`, so a call that slips through prints `not sent`. Tick the item the ping would discharge `skipped` with `pings are off`.
- **The calling skill passes its run's threshold** as `--info` or `--warn` on the run's first ping, and again when the run's threshold changes. Every other ping it sends carries no threshold.
- A bare invocation with no context from a calling skill produces a vague ping. If you are the caller and cannot say what the ping is about, you are not ready to send one.
- This skill sends exactly one notification per invocation and returns. It never loops, waits, or polls for a reply — the notification is one-way by design and nothing comes back through it. The user answers by taking the session over from their phone, which arrives here as an ordinary prompt over Remote Control rather than as a reply to the ping.

## Important Rules

- **Never send a body without context.** "Done", "Finished", "Task complete" are failures. State what the work was and what is needed.
- **Never exceed 75 words.** A notification that has to be opened and scrolled has failed at the one job it has. Over budget means cut, never means send anyway.
- **Never say what is or is not needed unless you know.** If the user has to do something, name it. If they do not, say so explicitly — "nothing needed" is information.
- **Never name the transport.** Say "your phone" or nothing. The transport is a per-machine detail of `notify-send.sh` and this skill is identical on every machine.
- **Never put the body in the argument list.** `--body -` carries quotes, apostrophes, backticks and newlines through untouched; an argument does not. **A quoted heredoc and a redirect from a file are equally correct**, because `notify.py` reads stdin either way. Keep both, because the worktree isolation guard **reads the text of the whole command, heredoc body included**, and refuses one that feeds a script outside the worktree any text naming `git`; a redirect keeps the prose out of the command. Never rebuild the envelope or the session state file here either — `notify.py` owns both.
- **An explicit ping bypasses every gate but the threshold, deliberately.** `--ping` never enters the hook's event handler, so `min_turn_seconds`, `min_interval_seconds`, quiet hours and subagent suppression do not apply. The threshold does, except on the ping that arms the session, a ping that passes `--threshold`, and a `done`, `ready` or `paused` ping. It still depends on `~/.claude/notify.json` being configured.
- **Never arm a session without sending.** `notify.py --ping` writes `armed_at` only after the sender returns cleanly, and exits non-zero when it does not.
- **Never fail silently.** Non-zero exit from `notify.py --ping` gets reported in chat with the sender's stderr intact.
- **One ping per request.** If the user wants to be told again later, they will ask again, or a longer-running skill will call this one again at its own checkpoint.
