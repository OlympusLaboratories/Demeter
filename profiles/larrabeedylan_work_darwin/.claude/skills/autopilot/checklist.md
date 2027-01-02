### The run checklist

A run composes a dozen skills in a fixed order and has to remember, unprompted and across a context long enough to be compacted, everything it still owes. **This file is not that memory.**

So the run keeps a checklist, and the checklist is a **published page**. `~/.claude/scripts/run-checklist.py` renders and publishes it, and the page embeds its own items as a JSON block, so reading the artifact back hands the run its obligations as data rather than as prose to parse. Run `run-checklist.py rules` for the subcommands and the guarantees; it is generated from that script's own source.

**The page is the source of truth, not the context window.** Re-read it at **every step boundary and after every notification wake**, and update it in place as items complete.

**Updating it is one command, and that is the whole point.** `tick` reads the items, sets the states, validates, re-renders and publishes against the recorded hash in a single call:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  commit=done 'pipeline=in-flight:a Monitor on the change request' --publish
```

`ID=STATE` for each item, where the text after a colon is **what it is waiting on** for `in-flight` and the **note** for anything else. An id the page does not have is an error naming the ids it does have, so a typo fails loudly instead of leaving the item behind. Leaving `in-flight` clears `waiting_on` by itself, so a finished item cannot keep advertising a blocker that is gone.

**Run it in the same tool-call batch as the step it records.** This is the rule that actually keeps the page true. **A turn that ends with the page describing an earlier step than the run has reached is a defect**, in exactly the way a turn that ends with nothing armed is — and the stamp on the page is what makes it visible to the person refreshing it.

**The user refreshes one link and sees where the run is.** That is the whole reason this is a published page and not a file in the scratchpad: it is readable on a phone, mid-run, by the person who is not watching the terminal. So the page carries a per-item state and an updated-at stamp, and a refresh that shows a later stamp is what proves it is live rather than frozen.

| Profile | `artifact_store` | First publish | Every later write |
|---|---|---|---|
| home | `auto` → mnemosyne | `run-checklist.py publish`, which is `publish-artifact.sh --purpose tasks` | the recorded hash becomes `--update`, so the URL holds |
| work | `claude` | the **Artifact** tool, on the rendered page, then `run-checklist.py record <items>.json <url>` | a publish with the same `url` |
| anything with no store | — | exit `3`, so the rendered file stays local | rewrite that file |

`--purpose tasks` is the whole of the configuration: the script looks up `tasks_folder` itself, omits the folder flag when that key is empty, and publishes the page **public** — a private artifact is a 404 to everybody but an admin, which is the one reader this page does not need to reach. Never pass `--folder` with a name of your own.

**The link must never change for the life of the run.** It is written into the change request description once, early, and the user keeps it open. So the first publish records the page's identity — the mnemosyne hash, or the Artifact tool url — in the run state, and **every later write is an update against that identity**. A second plain publish is a defect, not a cosmetic one: it mints a new link, leaves the one in the description frozen at step one, and nothing reports that it happened.

**Exit `3` means this machine has no self-hosted store.** That is an ordinary answer, not a failure: follow the `next=` line it prints, or with no Artifact tool keep the rendered file, say so in one line, and carry on. Never guess at another store. A publish that fails mid-run must not lose the checklist either — the items are in the run state, so say the page is stale rather than letting a stale page pass as current.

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

**Adopt the existing checklist; do not publish a second.** On a hand-off the fix skill published it and handed over the items file, its url and its hash — use them. The items file is the one to keep hold of: besides the obligations it carries `plan_page`, which Step 4b writes into the change request's description, and `run.implementer`, the agent ID that every code fix is sent to, which the published page leaves blank. On a direct invocation the fix skill called at Step 1 does the same. The one route with no checklist to adopt is a mid-run amendment arriving on work that was never a fix-skill run, and that is the only route that publishes one here.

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

Pass `--repo none` for work in no repository. Add `--review`, `--diagram` and `--merge` for each of those flags that resolved true (a `--review` that names a provider did), `--claim` when `merge_claim_label` came back non-empty, `--iac` when the branch carries an infrastructure plan — which on this route you can see, the work already existing — and `--branch-mode default` on a run committing to the default branch. Record the `url=` and `hash=` it prints; every later write is an `--update` against that hash. That first publish opens the page in the browser. On exit `3`, publish with the **Artifact** tool and run `run-checklist.py record <items>.json <url>`, which opens it once.

**Then tick what the work has already discharged, in one command**, before anything else. An amendment lands on work in flight, so the page is seeded describing a run at step one while the commits, the change request and sometimes the review already exist — and a page that wrong is worse than the absence it replaced, because `standing()` reads it as a stalled run with everything still outstanding. `reconcile` derives the forge-observable ones; `arm` and `plan` are yours to tick from what has actually happened, and `plan=skipped:<reason>` is the honest answer where this work never had a plan gate.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
