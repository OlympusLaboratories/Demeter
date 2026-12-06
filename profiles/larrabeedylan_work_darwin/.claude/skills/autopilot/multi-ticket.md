# autopilot: a change covering several tickets

Step 4b reads this file when the change closes or contributes to more than one ticket.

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

**None of this is trusted to have worked.** The merge-time transition is inferred rather than measured, so Step 11 reads every covered ticket and attaches the merge request to the ones the integration missed. That is what makes shipping on these forms safe: it is verified on every run that uses it rather than once.
