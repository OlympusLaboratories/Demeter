# Filing a problem a run found and does not fix

The fix skills and `autopilot` read this file, and it is the one copy of these rules. A run often finds a real problem that its own change does not fix. One that is Medium or higher becomes a Linear ticket in **Triage**, out of the user's backlog, until the user or a scheduled job takes it up. A Low one is dropped. The one exception is a problem that blocks a ticket of an initiative.

## Note it when you see it

Append one line to `~/.claude/pause-state/<repo>.found.md` as soon as you see the problem, with `<repo>` as in the pause state's file name, which is `none` in a run with no repository. A compaction, a pause or a dead session loses whatever is only in the conversation.

```markdown
- <date> · <branch> · <repository>/<file>:<line> · <what is wrong> · <what you read or ran that shows it>
```

For a problem in no repository, write the system and its setting in place of the file.

Never write a secret value there or in a ticket. Name the variable, or the file and line that holds it.

Only the main session writes this file. A subagent reports the problems it saw, and the main session notes them. Do not widen the change to fix one.

Note a problem only when it is Medium or higher by the table in *The ticket*, or when it could block a ticket of an initiative. It can come from anywhere: the code you read, a test or a tool that misbehaved, a deploy, a review finding that belongs to another change, work this change leaves out on purpose, or a shortcoming in a skill. A skill's own ticket belongs to the repository that ships the skill, and you still name the shortcoming to the user in one line.

## What earns a ticket

File a problem when it is Medium or higher by the table in *The ticket*, or when it blocks a ticket of an initiative, and you can point at it and say how somebody would know that it is fixed.

Delete the line and file nothing for these:

- a defect this change made, or anything this change has to fix. Fix it here.
- a guess, where nothing you read or ran shows the problem.
- taste, where nobody would act differently after the fix.
- a Low problem that blocks no ticket of an initiative. Never raise a priority to get it filed.

A line from an earlier run can be out of date. Judge its priority by the table again, whatever the line says, and check that the problem is still there before you file it.

## Search before you file

Find the Linear tools by keyword: `+Linear search entities` to search, `+Linear list issues` to list, `+Linear create issue` to file, `+Linear comment` to comment, and `+Linear update issue` with `max_results: 10` to change one. Search for the same root cause rather than the same words, in every state, Triage and archived tickets included. Then list the open tickets that carry the label `found in passing`, because a search can miss one filed minutes ago.

| What you find | What to do |
|---|---|
| An open ticket with the same root cause | Comment there with what this run saw. File nothing. |
| One of those that blocks a ticket of an initiative | Read it again, because the user may have declined it. If it is still open, comment and add the relation that *A problem that blocks an initiative* describes, whatever its state. Only if it is still in Triage, also move it to the backlog, in one update with the relation: its `Initiative` and `Phase` labels become the ones that section names, and its other labels stay. |
| A canceled one | It was declined. File nothing, and say so in the report. |
| A completed one | Never reopen it. File a new ticket for what is left, related to the old one. |
| Two or more open ones that share a root | Comment on one, and recommend in the report that the user merges them. |

## A problem that blocks an initiative

`/next-task` holds back a ticket in Triage, and offers the ticket that waits for it as free to start. **So a problem that blocks an open ticket of an initiative goes to the backlog instead.**

Before you file, list the open tickets that carry a label of the `Initiative` group, to the last page. A filter on the ID of the group itself returns the tickets of every label in it. Read the description of each one that the problem could touch. **The problem blocks a ticket only when that ticket cannot be finished, or cannot run, until the problem is fixed.** The same files or a related subject is not a block. When you are in doubt, it is not a blocker.

A blocker differs from the ticket described below in three ways:

- **State:** the backlog, by its state type `backlog`.
- **Labels:** also the `Initiative` label of the ticket it blocks, and that ticket's `Phase` label when it has one. When it blocks several, take both from the one with the lowest phase.
- **Relation:** it blocks each of those tickets. This replaces `related` where one of them is the ticket this run works. Where a ticket has subtasks, link the subtask that waits, never the parent.

**The limits in the next section do not apply to a blocker.** Always file it, whatever its priority, and do not count it.

## How many

**File at most five tickets in one run, the worst first.** One root cause is one ticket, however many places show it.

**Two cases file only Urgent and High:**

- The ticket this run works carries `found in passing`. File at most one. A job that works these tickets would otherwise add them faster than it closes them.
- 50 or more open tickets carry that label.

A line you did not file for one of these limits stays in the file, and a later run in this repository files it.

## The ticket

Set each of these when you create it:

- **State:** Triage, by its state type `triage`. Only a blocker goes to another state.
- **Team and project:** those of the repository that has the problem. A completed project still takes the ticket, so leave the project's status alone. A problem in no repository takes those of the ticket this run works. With no such ticket, leave the line in the file and report it: never ask for a repository.
- **Priority:** always one of the four, because a job works the highest first.

| Priority | When |
|---|---|
| Urgent | A secret or private data can leak, data can be lost, or something in use is broken now. |
| High | Work can ship wrong, or a check can pass when it should fail, and nobody would notice. |
| Medium | Something in use gives a wrong result, or costs time or money again and again, and the evidence shows it happening, not only code that allows it. |
| Low | Everything else: wrong wording in a document or a message, a missing test, a refactor, a hardening step, a case nobody has met. In doubt between Medium and Low, it is Low. |

- **Labels, by ID:** `found in passing`, one Complexity and one Risk label chosen by their descriptions in Linear, and `Bug` for wrong behaviour. Get each ID by listing the workspace's issue labels (search `+Linear list issue labels`), and for a label you create, use the ID the creation returns. When the workspace has no `found in passing`, create it for the whole workspace, in no group, with the description `A problem noticed during other work. Filed to Triage.`
- **Relation:** related to the ticket this run works, if there is one. Set no parent and no assignee, and on any ticket but a blocker no blocking relation and no `Initiative` label. A parent would stay open for it, and `/fix-linear` stops to ask about a blocker.

Somebody who never saw this run must be able to start from the description alone:

```markdown
**Repo:** <owner/name>
**Found:** <date>, during <ticket or pull request url>, at <default branch commit>

## What is wrong
## Evidence
<file:line, the command, and its output>
## Suggested fix
## How to verify
<a command, and the exact result that shows it is fixed>
## Human steps
- [ ] **Before start:** <what the person does or decides>. Cannot be confirmed by an agent.
```

**For a problem in no repository**, write `none, on <the system>` on the `Repo:` line, and leave the commit out of `Found:`.

**Add `## Human steps` and the label `needs human` only when the fix needs a person**, a decision included, in the form that Step 1e in `~/.claude/skills/fix-linear/human-steps.md` reads. Leave the section out otherwise. A job skips a ticket with that label.

Read each ticket back, and check its state, priority, labels, relations and project. Then delete its line from the file. A line that a comment or a declined ticket settled goes too. Another run can be writing the same file, so read it again just before you change it, and remove only the lines you settled.

**When Linear cannot be reached, leave every line where it is** and say so in one line. When the team has no Triage state, file only the blockers, leave every other line in the file, and say so too. It never fails the run.

## Say what you filed

Give each new ticket's identifier, title, priority and link in the report, then the number of lines left in the file. For a blocker, filed, moved or only linked, also name the ticket that waits for it. Name an Urgent one first, and in the closing ping too when that is still to come: nobody is watching Triage.
