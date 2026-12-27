### The re-auth gate — stop, say which credential, and wait

A command that fails for a missing or expired login is not work to route around. **The trigger is naming the credential, not failing twice**: `invalid_grant` or `invalid_rapt`, any message telling you to run `gcloud auth login` or `gcloud auth application-default login`, `Reauthentication required`, `ERR_PNPM_FETCH_403` from a registry behind a minted token, a `401` or `403` from the forge API, a non-zero auth-status check on the adapter `skill-env.sh` resolved, an expired cluster credential, `Resource not accessible by integration`. Anything meaning *log in again* is in the list.

When the implementer reports a credential failure, this session runs the gate and then resumes it with `SendMessage`. Do four things, in this order, in the same turn:

1. **Print the steps in the chat**: where to run the re-auth command, the exact command in a fenced block of its own, and what it prints when the login worked. The command is the user's to run.
2. **Record the blocker on the run checklist**, against whichever item is in flight — `implement=in-flight:waiting on gcloud ADC re-auth`.
3. **Send a `permission` ping** with the `ping` skill, naming the credential and carrying the same command.
4. **Call `AskUserQuestion`** — header `Re-auth`, options `Yes` and `No`, question `Have you reauthenticated? <what expired>. The steps are in the chat.` The question text *is* the push notification's body, so it must name what to re-authenticate. It never carries the command: the chat and the ping do.

**`Yes` is verified once, with the command that failed** — the same command, not a cheaper substitute and not a variant. Still failing means the wrong account or the wrong project: say what it printed and ask again.

**`No` does not continue past the gate.** No retry, no substitute command, no second credential path, no other account. Work that genuinely does not need the credential carries on, while the credential-dependent step stays open and named, never faked and never reported as done.

**Banned outright**: deriving a new way around the credential at runtime; a token read out of somewhere it was not offered from; switching the verification off; downgrading it to a check needing no credential and reporting *that* as the check; and declaring the change unverifiable without having told the user.

**A fallback this skill already names is not a workaround.** The offline harness in `~/.claude/skills/fix-freeform/build.md`, and any other technique this skill records, may be used *after* the gate has fired, with its ceiling reported honestly.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
