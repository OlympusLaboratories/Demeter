### The re-auth gate

A credential this session cannot renew is not a problem to solve. It is a question with one answer, and the answer belongs to the user.

**The trigger is naming the credential, not failing twice.** The defect this gate exists for is never failing to notice — a run knows perfectly well what `invalid_rapt` means. It is noticing and then spending the next half hour hunting for a route around it, arriving at something worse than what it replaced and usually resting on a guess. So the moment a command fails for a missing or expired credential **and you can say which one**, you are already past the threshold: that recognition is the stop, and Rule 4's *read the log and classify it first* has already been satisfied by reading it. A second attempt settles nothing here.

What the trigger looks like, so it fires rather than being reasoned about: `invalid_grant` or `invalid_rapt`, any message telling you to run `gcloud auth login` or `gcloud auth application-default login`, `Reauthentication required`, `ERR_PNPM_FETCH_403` from a registry behind a minted token, a `401` or `403` from the forge API, a non-zero auth-status check on whichever adapter `skill-env.sh` resolved, an expired cluster credential, `Resource not accessible by integration`. The list is not a filter — anything meaning *log in again* is in it.

**Four things, in this order, in the same turn:**

1. **Print the steps in the chat**: where to run the re-auth command, the exact command in a fenced block of its own, and what it prints when the login worked. This is the one shape of command that is genuinely the user's to run, so it is Rule 14's own carve-out rather than an exception to it: the credential is one this session cannot see.
2. **Record the blocker on the run checklist**, against whichever item is in flight — `implement=in-flight:waiting on gcloud ADC re-auth`. The page is the only place that survives a compaction, and a run blocked on a login with nothing saying so on the page reads as a run still working.
3. **Send a `permission` ping** — the level the `ping` skill already maps `auth` to — naming the credential and carrying the same command. This is the exception named in **Asking mid-run**: a re-auth is answered at a machine rather than on a lock screen, so it earns the second message.
4. **Call `AskUserQuestion`** — header `Re-auth`, options `Yes` and `No`, and a question reading `Have you reauthenticated? <what expired>. The steps are in the chat.`

**The question names the credential, because the question is its own notification body, and it never carries the command.** `notify.py` returns the `AskUserQuestion` text verbatim for the push, so a bare *Have you reauthenticated?* reaches a lock screen saying nothing about what to re-authenticate. The command is in the chat and in the ping, because a dialog turns a step into one dense line. The two options stay `Yes` and `No`.

**`Yes` is verified once, with the command that failed.** An answer is a claim, and checking it costs one command — the *same* command, not a cheaper substitute and not a variant. Still failing means the wrong account or the wrong project, which is the common case and not something to guess at: say what it printed and ask again. Never a third variation.

**`No` does not continue past the gate.** No retry, no substitute command, no second credential path, no other account. Work that genuinely does not need the credential may carry on — code, commit message, description — but the credential-dependent step stays open and named: never faked, never reported as done, and never *cannot observe* upgraded into success. If nothing left can proceed, say which items are blocked and on what, then pause, which is what Rule 2 already requires of a turn with nothing armed.

**What is banned, named rather than implied**, because every one of these has looked reasonable from the inside: deriving a new way around the credential at runtime; a second credential path, a different account, or a token read out of somewhere it was not offered from; switching the verification off; downgrading it to a check needing no credential and then reporting *that* as the check; and declaring the change unverifiable without having told the user, since the honest ceiling is reportable and silence is not.

**A fallback this skill or the calling skill already names is not a workaround.** The borrowed `node_modules` tree and the provider-free Terraform harness in the fix skills are recorded, measured techniques — use them, after the gate has fired, and report their ceiling honestly. The whole section turns on that distinction: a technique somebody wrote down and a technique invented at 2am under token pressure are not the same kind of thing, and only the second one is what the user is complaining about.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
