# Brief Templates

## One brief

The title is the name of the thing wanted. A phase brief is titled `Phase <n>: <name>`, and an unscheduled one `Later: <name>`. A `Later:` brief starts with the line `Not scheduled.`

```markdown
## Goal
One to three sentences: what exists when this is done.

## Why
The problem, or what it makes possible.

## In scope
* What is wanted, one outcome or part to a line.

## Out of scope
* What is left out on purpose, and where it went.

## Decisions this phase inherits
* **Decided:** what the user said or chose.
* **Assumed:** what was proposed, with the reason in a few words. The spec can change it.

## Depends on
* An earlier phase, a purchase, an account, another project. "Nothing" where that is so.

## Done when
* A result somebody can observe, including a failure case where one matters.

## Questions for the spec
* Every open choice about how to build it, with the fact or link that bears on it.
```

A brief that was not split says `## Decisions` instead of `## Decisions this phase inherits`.

- Keep a brief to about two pages. A longer one is usually two phases.
- Leave out a section with nothing true to put in it, except **Done when**.
- Put a warning, such as a risk of lost data, above the list it applies to.
- Give something the user asked for that fits no section a section of its own.

## The overview, only when split

The title is `<name> phases: overview`.

```markdown
How to use these: turn one brief into a spec, have it built, then start the next.
**Decided** means you chose it. **Assumed:** means it was proposed while drafting, and the spec can change it.

## Phases

| # | Phase | Ends with | Depends on |
|---|---|---|---|
| 1 | <link to its brief, or to its spec where it has no brief> | | |
| Later | <link to its brief, or only its name> | | |

## How you work
What holds for every phase.

## <Facts that every phase shares>
Machines, accounts or repositories, as one table with a **Not known** column. A Mermaid diagram when the notes ask for one.

## Where each item of your notes lands

| Item in the notes | Phase |
|---|---|
```

The last table has one row for each item of the source, or for each group of items that land in the same place. It is what shows that nothing was dropped.
