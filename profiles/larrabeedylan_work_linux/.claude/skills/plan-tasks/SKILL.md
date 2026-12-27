---
name: plan-tasks
description: Cut a finished spec into Linear tickets, one per task, each in the project of the one repository it changes. Shows the full plan first, and writes to Linear only after the user approves it. Use when the user says break this spec into tickets, plan the tasks, create the tickets for this design, or runs /plan-tasks.
---

# Plan Tasks — Turn One Spec into Linear Tickets, One per Task

Read one spec, cut its work outline into tasks, and create **one Linear ticket per task**, each in the project of the one repository it changes.

**There is no ticket above the tasks.** The initiative has that role, or the project when the scope is smaller. Only a task too big for one merge request gets a parent ticket, with small subtasks under it.

Somebody must be able to pick up each ticket cold: implementable **to spec by a coding agent**, and **understandable by a human** who has not read the spec.

This skill writes to Linear only once, at the end, after you show the full plan and the user approves it.

**Parameters:** `$ARGUMENTS`

```
/plan-tasks <spec>
/plan-tasks <spec> --assignee me --label platform --shallow
/plan-tasks <spec> --team PLAT --project "K8s Self-Service"
/plan-tasks <spec> --dry-run
```

| Part | Meaning |
|---|---|
| `<spec>` | The one document that holds the design and the work outline. A Linear document, a Notion URL, a local file path, or any URL. `/spec` writes one. |
| `--team <key or name>` | Linear team for the tickets, where it is one of the project's teams. |
| `--project "<name>"` | Linear project, only for a spec that is attached to no Linear project or initiative (Step 2a). |
| `--assignee <name\|me\|none>` | Default `me` — every ticket starts assigned to the user running the skill. |
| `--label <name>` | One more label for every ticket, repeatable. |
| `--shallow` | Skip the codebase probe (Step 3c). Cut from the spec alone — faster, and much likelier to produce tickets that don't match the repo. |
| `--no-fanout` | Do the codebase probe inline instead of dispatching subagents. Use for small specs (≤ 4 expected tickets). |
| `--dry-run` | Ask the same questions and show the same plan, then stop after Step 7. Write nothing to Linear. |

If no spec is given, ask for it and stop.

---

## Step 1: Load the Spec

Load `ToolSearch` tools as needed: `select:mcp__claude_ai_Notion__notion-fetch`, `select:WebFetch`, and the Linear ones by keyword.

**Find every Linear tool by keyword**, because the connector has renamed its tools before. Put the job's verb in the `ToolSearch` query, because a noun alone, such as `+Linear document`, returns mostly tools that create and delete. Search `+Linear retrieve entities` to find or read one, `+Linear list issues` to list them (or `projects`, `documents`, `teams`, `issue labels`, `issue views`), `+Linear create issue` to create, `+Linear update issue` or `+Linear update initiative` with `max_results: 10` to change, and `+Linear current user` for the user's own ID. Use the tool whose description matches the job. **Never use a tool for an "initiative update"**, which posts to the whole workspace. Its own schema wins over any field name written here. Only when the keyword search finds nothing is Linear not connected: say so and stop.

1. **Notion URLs** (`notion.so/…`, `notion.com/…`, `*.notion.site/…`) → `mcp__claude_ai_Notion__notion-fetch` with the URL as `id`. If the fetch fails, retry once, then try `notion-search` on the page title. If the Notion MCP server is unauthorized, say so plainly and stop.
2. **Local paths** → `Read`. **Linear documents** → the Linear tool that retrieves a document, with its text and its parent. **Anything else** → `WebFetch`.
3. **Follow one level of sub-pages and links.** Specs routinely push detail into child pages ("Phase 2 detail", "API shapes", "Migration plan"). Fetch those that are clearly part of this spec. Do not crawl the workspace.
4. **Read the comments** on the spec if the tool exposes them. Late decisions live in comments and contradict the body more often than not.

Then state a **checkpoint** to the user before continuing:

> Loaded **Spec:** _<title>_ (<url>) — <one line on what it decides>
> Attached to: <initiative or project, or nothing>
> Repositories it changes: <owner/name>, …
> Tickets I expect: ~N

**Keep the spec's canonical URL verbatim.** Every ticket carries it.

---

## Step 2: Set the Scope

Nothing is created in this step. Put the questions it raises to the user with `AskUserQuestion`, together where you can.

### 2a. The scope comes from the spec's parent

| The spec is attached to | Scope |
|---|---|
| An initiative | A multi-project run over the projects of the repositories that the spec changes (Step 2b). |
| A project | A single-project run in that project. |
| Another document | That document's own parent decides. |
| Nothing, or it is not a Linear document | `--project`, else ask which project or initiative it belongs to. |

### 2b. Map every repository to its project

List the repositories that the spec's work changes. Each task changes exactly one of them, and its ticket goes into that repository's project. A repository the spec names only as a reference or a pattern to copy gets no project and no ticket. You may still read it.

- **Single-project run, one repository:** it goes into that project, whatever its name.
- **Multi-project run:** match the repository's name to the name of any project in the workspace, ignoring case and punctuation. The project needs no link to the initiative.
- **No matching project, or more than one:** ask. Offer the closest existing projects, a new project named after the repository, and stopping.
- **A second repository in a single-project run:** ask whether its tasks go into the project of its own name, stay out of this run, or stop the run.

**Never link a project to the initiative, and never remove a link that exists.** The initiative's label is what joins a ticket to it (Step 2e).

The map is part of the plan in Step 7, and the user confirms it there once. Never ask again for each ticket.

### 2c. Team and assignee

Use `--team` where it is one of the project's teams. Otherwise use the project's only team, or its lead team when it has several. Look up the user's own ID for the default assignee.

### 2d. A finished project is a question

Read each project's status type. For every project whose type is `completed` or `canceled`, tell the user and ask once: **reopen it** as in progress, **add the tickets and leave its status**, or **stop**.

### 2e. Read the labels

List the labels of each team and of the workspace, with groups and descriptions. Ask for the groups themselves, because the list can leave them out, and read every page. Step 4 chooses from this list.

**Settle the scope labels here.** Every ticket of the run gets each of them:

- **On an initiative run, `Initiative › <initiative name>`.** It is an issue label. Linear's labels for initiatives themselves cannot go on a ticket. A single-project run has neither this label nor the view of Step 2f.
- **For a spec of one phase, `Phase › Phase <n>`**, on an initiative or a project. `/next-task` holds a later phase back by this label alone.

**A `--label` from the `Phase` group, or named `Phase <n>`, is the phase label.** Otherwise take `<n>` from the spec's title, such as `Phase 2 spec: <name>`. When it names no phase, list the live documents of that initiative or project, and use the number of the `Phase <n>: <name>` brief that covers the same work. With no brief of that form, there is no phase label, unless the text says that the spec itself is a phase. Then ask which phase it is, or none. Ask the same when the brief is not clear, for a `Later:` brief, and when the title or the briefs give several numbers. **Never use a phase that the text only mentions, or one of its own work outline.**

1. **Find each label's group first**, `Initiative` or `Phase`. It belongs to the whole workspace, and a ticket can carry only one label from it. When it is missing, plan to create it.
2. **Then find the label by its name**, without its group prefix, ignoring case and punctuation. The first row that fits wins:

| Where the label is | What to do |
|---|---|
| In its group | Use it. |
| Outside any group | Plan to move it into the group, after the check in Step 2g for tickets with another label of the group. Never create a duplicate. |
| In a different group | Ask before you move it: move it, or stop. |
| Nowhere | Plan to create it in the group, with the initiative's exact name, or as `Phase <n>`. Initiatives share that one, so its description names none. |

**Ask as well** when the group is a plain label, allows several labels on one ticket or is one team's own, and when the matching label is one team's own.

**On every run, find the workspace label `needs human` too**, ignoring case. Step 4 gives it to each ticket with a human step. When a ticket needs it and it is missing, plan to create it for the whole workspace, in no group, with the description `The ticket has a step only a person can do. See its Human steps section.` Ask when the only label of that name is one team's own.

### 2f. Find the initiative's view

On an initiative run, one shared view shows the initiative's tickets from every project, and the initiative links to it. Reuse a view that exists. Look in this order:

1. The views among the initiative's own links. Take the one that filters on the initiative's label.
2. The shared issue views of the workspace. Ask for each view's filter, read every page, and take the one that filters on that label. A matching name alone is not enough.

**Change nothing in a view you reuse.** Plan only its link when the initiative has none, and say in the plan when the view hides sub-issues. With no view to reuse, plan one:

| Part | Value |
|---|---|
| Place | The whole workspace, shared |
| Name | The initiative's name |
| Description | `Every ticket in the <initiative name> initiative, across projects. Canceled tickets are hidden.` |
| Filter | The initiative's label, and a status type that is not canceled |
| Display | A list grouped by project and ordered by priority, with all completed tickets and with sub-issues |
| Link on the initiative | The view's URL, titled `All <initiative name> tickets` |

### 2g. Find the tickets of an earlier run

A rerun must not create duplicates. Search every ticket, closed and archived ones included:

1. Filter all tickets on a description that contains the trailing ID of the spec's URL.
2. List the tickets of each project in scope, and compare their titles and their attached links on your side, because attached links cannot be filtered.
3. On an initiative run, list the tickets in every project that carry the initiative's label, and compare them in the same way.

A task that already has a ticket keeps it, closed or not. Show those tickets in the plan and create only the tasks that have none. When a ticket no longer matches the spec, say so and leave it alone.

**An interrupted run can leave parts unwritten.** Compare the `Blocked by:` line of every ticket you found with its relations. Also note each ticket of this spec, closed ones and subtasks included, that lacks a scope label. The plan adds the label and changes nothing else on that ticket.

**A ticket that carries a different label of a scope label's group is a question, never an overwrite**, because it can hold only one. Ask whether to replace that label or to leave the ticket as it is. When Step 2e plans to move a label into a group, ask the same about every ticket that carries both that label and another label of the group.

When every task has a ticket, say so, and go to Step 7 with only what is missing as the plan: a blocking relation, a scope label on a ticket, a label to create or move, the view or its link. With nothing missing, stop.

---

## Step 3: Probe Every Repository

The spec describes intent. The repository decides what a single MR can actually contain.

### 3a. Find each checkout

Take the current repository first, then the folders beside its main checkout. The main checkout is the parent folder of what this prints:

```bash
git rev-parse --path-format=absolute --git-common-dir
```

A folder is the right one when `git -C <folder> remote get-url origin` names the repository. **Take each repository's name from the path of that URL, without `.git`** — `org/api` from `git@host:org/api.git` — because `/fix-linear` compares the ticket's **Repo** line with the same path. **Ask the user for the path of a repository you cannot find.** Never read a different repository in its place.

### 3b. Check that each checkout is current

```bash
git -C <path> ls-remote --symref origin HEAD
git -C <path> fetch origin --quiet
git -C <path> rev-list --count HEAD...origin/<default>
```

`<default>` is the remote's default branch, which the first command prints after `refs/heads/`. When it exits 0 and prints nothing, the repository is empty: skip the count, and treat every path in it as new.

Anything but `0`, whether the checkout is behind or ahead, or a checkout on another branch, means its files are not what a new branch starts from. Read through the remote branch then, with `git -C <path> show origin/<default>:<file>` and `git -C <path> grep <pattern> origin/<default>`. Never pull, switch or change a checkout. When the first command or the fetch fails, say so in the plan.

### 3c. Probe

Skip only under `--shallow`, and when you skip, say in the final output that the cut comes from the spec alone and is unverified.

**Fan out.** Dispatch `Explore` subagents in parallel — one per major area the work outline names, and never one for two repositories. Pass `model: "sonnet"` on each, and send the `Agent` calls in a single message so they run concurrently. Under `--no-fanout`, do this inline.

Brief each subagent:

> Read this excerpt of a spec: `<area section>`. Look only in `<absolute path>`, and read files there the way this says: `<working tree, or origin/<default> through git show and git grep>`. Skip any `.claude/worktrees/` folder inside it, which holds other copies of the same files. Do not write anything. Find:
> - `entry_points`: the files, modules, and functions this work must modify, most-central first, with real paths, and `new` beside a path that does not exist yet
> - `patterns`: how this codebase already does this kind of thing (the file to copy from), with a path and a one-line description
> - `contracts`: schemas, interfaces, API types, or generated code this work must fit or regenerate
> - `tests`: where tests for this area live and how they are run
> - `size_signal`: rough scale of the change — files touched and whether it drags a migration, a codegen step, or a config rollout with it
> - `landmines`: anything that will surprise the implementer (generated files, a lockstep deploy, a shared fixture, a flag system)

Collect the results into one table keyed by repository and area. Where the spec names a file or symbol as existing and it does not, **say so explicitly in the plan**, so no ticket sends anyone to find it.

---

## Step 4: Cut the Work into Tasks

**One task is one part of the work outline in one repository, and one ticket.** A merge request never spans two repositories. Work that touches two becomes one task in each, and one blocks the other.

### What "one reviewable MR" means

A ticket fits one MR when **all** of these hold:

1. **One concern.** It can be described in a single sentence with no "and".
2. **Reviewable in one sitting** — as a rule of thumb under ~400 lines of hand-written diff, excluding generated files, fixtures, and lockfiles, and counting identical or mirrored copies of a file once. A change that is mostly codegen can be much larger; say so in the ticket.
3. **Independently mergeable.** It can land on the default branch on its own without breaking it — behind a feature flag, additive-only, or genuinely inert until a later ticket wires it up.
4. **Independently verifiable.** It carries its own tests, or a stated manual verification, that pass at the moment it merges.
5. **At most one schema migration**, and a migration is additive-only and separate from the read/write switch that uses it.
6. **No half-done renames or partial refactors** left behind for a later ticket to finish.

### Simple or complex

- **A simple task passes all six.** It is one ticket and one MR.
- **A complex task has one outcome but fails one of them.** It becomes a parent ticket with two or more subtasks. Each subtask passes all six and is one MR.
- Subtasks stay in the parent's repository and project, one level deep. **A parent with one subtask is a simple task.**
- **The parent is never worked itself.** It has no MR. It holds the goal and what "done" means.

### How to cut

- Start from the work outline, then **re-cut it** where the repository disagrees.
- Prefer **vertical cuts that ship something observable** over horizontal layers ("all the types", then "all the handlers"), unless the layers genuinely land independently.
- **Split** anything that: touches more than one deployable in a way requiring lockstep, mixes a migration with logic that reads it, mixes a refactor with a behavior change, or has more than one acceptance criterion pointing at unrelated behavior.
- **Merge** anything that: cannot be tested without its neighbor, is a two-line change plus its caller, or would leave the tree in a state nobody could review in isolation.
- Put **scaffolding first** (flags, config schema, interfaces) and **cleanup last** (flag removal, dead-code deletion, doc updates). Both are real tickets; do not smuggle them into the last feature ticket.
- **More than ~15 tickets with an MR** (parents do not count) means you are ticketing individual commits — check with the user before going that fine.

### Order

For each ticket record `blocked_by`: the tickets whose merge it truly needs, in any repository. An output another repository must ship first counts. Distinguish a **hard** dependency (won't compile, test or run without it) from a **soft** one (same files, merge conflict). Only hard dependencies become blocking relations in Linear, which work across projects. Soft ones become a "Notes" line in the description.

**A blocking relation joins two tickets that each have an MR, never a parent.** Nothing merges for a parent, so it would block for longer than the work it stands for. When a task needs a complex task, it is blocked by the subtask that delivers what it needs.

### Human steps

**A human step is one an agent cannot do**: accept terms, create a cloud project or a billing link, create a signing key or a secret value, log in to an account, change a setting in a web console, or check something on a physical device. A step the agent has the access and the authority to do is not one.

List the human steps of every ticket that has an MR, from the spec and from Step 3. Write each one down with three things:

1. **When it is due.** **Before start** when the work cannot be written or tested without it. **Before merge** when the change must not land without it. **After merge** when it is only possible once the change has landed.
2. **Exactly what the person does**: the console, the setting, the name to use. Never write a secret value.
3. **How an agent can confirm it**: a command or a page that only reads, and what it then shows. Where there is none, write that an agent cannot confirm it.

**Split a step that an agent can confirm only in part**, so that each checkbox has one answer.

**Every ticket with a human step gets the label `needs human`**, beside the labels below. A parent gets neither the section nor the label, because nobody works it. Its subtasks carry their own.

### Labels and priority

The labels and the priority say how much review a change needs, so every ticket gets one label of each pair and a priority. A label's own description in Linear wins over this table.

| Group | Label | Choose it when |
|---|---|---|
| Complexity | `complex` | The ticket bundles several changes, touches three or more files, or adds new control flow. |
| Complexity | `simple` | Anything else: one concern, mechanical, reviewable in one sitting. |
| Risk | `high risk` | It changes behavior somebody can observe, an approval or lock path, or what a model is told to do. |
| Risk | `low risk` | Behavior stays the same or only tests change, and tests pin it. |

- **Judge from the Step 3 file list**, without generated files. Between two labels, take the heavier one and say why in the plan.
- **The `complex` label and a complex task are two different tests.** A ticket that fits one MR can still carry `complex`. A parent carries `complex` and the heaviest risk label among its subtasks.
- A ticket that fixes wrong behavior also gets the team's `Bug` label.
- **Every ticket also gets each scope label from Step 2e: every simple task, every parent and every subtask.** Linear does not copy a parent's labels to its subtasks, so choose them for each one.
- **Use the team's names exactly, and never invent a complexity or risk label.** Where the team has none, say so in the plan and leave it out.
- **Choose a priority for each ticket.** Start from the one the spec states, else the initiative's, else the project's. With none of those, ask once for the whole run which one to start from. Raise it for a ticket that holds up several others, fixes something broken now, or would be costly to get wrong. Lower it for work that can wait. Where a ticket departs from the starting priority, give the reason in the plan in a few words. A parent takes the highest priority among its subtasks.
- **Work out whether `/fix-linear` will review each ticket.** Read the section **Decide `--review` from the ticket** in `~/.claude/skills/fix-linear/context.md` and apply only its numbered rules, and its test for an unclassified ticket, to the labels and priority you chose. Do nothing else that section says. Read it on every run and never work from memory, because the rule lives there. The plan shows `yes` or `no`, `undecided` for a ticket the section calls unclassified, and `—` for a parent, which is never worked. When there is no such section, or `~/.claude/scripts/skill-env.sh get fix_review` prints `true`, the ticket does not decide the review: say so in one line and leave the column out.

---

## Step 5: Write the Descriptions

Every description serves two readers at once: a coding agent that must implement to spec without asking questions, and a human who must be able to read the ticket in two minutes and know what to build.

### Template

`/fix-linear` reads the **Repo**, **Spec** and **Safe to start now** lines and the **Human steps** section, so keep their form.

```markdown
**Repo:** <owner/name>
**Spec:** <spec url>
**Initiative:** <initiative name> — <initiative url>
**Part of:** <PARENT-ID>

## What and why

Two to four sentences of plain language. What changes, and why anyone wants it.
No jargon that isn't defined in this ticket or obvious from the repo.

## Scope

**In:** the concrete things this MR does.
**Out:** the neighbouring things it deliberately does not do, each with the title or
ID of the ticket that covers it.

## Where the code goes

| Path | Change |
|---|---|
| `services/foo/handler.go` | new endpoint `POST /namespaces/:id/grants` |
| `db/migrations/` | additive column `grants.expires_at` |

## How to build it

1. Numbered, imperative steps in the order to do them.
2. Real names: files, functions, flags, env vars, table and column names.
3. Point at the existing pattern to follow: "mirror `services/bar/handler.go`".
4. Enough that an implementer never has to invent an interface, unless this ticket is
   told to define it — but no code dumps unless an exact shape is already settled.

## Contracts

Any interface, schema, payload, or flag name that another ticket depends on, given
exactly as the spec or the code defines it. Where neither does: "Not defined yet. This
ticket defines it." in the first ticket of the blocking order, and that ticket's title
or ID in the others. Omit this section when nothing crosses a ticket boundary.

## Testing

What proves it works: the test files to add, the cases that matter, how to run them,
and any manual verification the automated tests can't cover.

## Acceptance criteria

- [ ] Each item independently checkable by someone reading the MR.
- [ ] Behavioral, not procedural — "grant expires after TTL", not "wrote a test".
- [ ] The flag/rollout state at merge time is one of these items.

## Human steps

- [ ] **Before start:** <what the person does>. Confirm: <a command or a page, and what it shows>.
- [ ] **Before merge:** <what the person does>. Cannot be confirmed by an agent.
- [ ] **After merge:** <what the person does>. Confirm: <a command or a page, and what it shows>.

## Dependencies

Blocked by: `PLAT-1599` in `<owner/name>` — needs the `Grant` type.
Safe to start now: no

## Notes

Gotchas from the codebase probe: generated files to regenerate, shared fixtures,
deploy ordering, anything the spec got wrong.
```

- **Initiative** appears only on an initiative run, and **Part of** only on a subtask.
- **Safe to start now** is `yes` or `no`. After a `yes` on a blocked ticket, say what to stub.
- **Human steps** holds each step from Step 4 once, one checkbox on one line, with its tag in bold. **Never repeat a step in Notes or How to build it.** Write `Confirm:` only where an agent can confirm the whole step.

### Voice rules

- **Address the implementer directly**, imperative mood. "Add", not "we should add".
- **Every term a newcomer wouldn't know gets defined once, in-line**, in six words or fewer.
- **Name real paths and symbols** from the Step 3 probe, and mark a path that does not exist yet as new. A ticket that says "the relevant service" has failed.
- **Do not restate the spec.** Summarize its decision in a sentence.
- **Target 250–600 words per ticket.** Past ~900 words, either the ticket is too big or the description is doing the spec's job.
- **Do not invent specifics the spec doesn't contain.** Where it is silent on something the implementer needs, write it as an open question in `## Notes` and raise it with the user in Step 7. This includes a format that crosses tickets or repositories: never settle an undefined one yourself. A plausible invention presented as spec is the worst thing this skill can produce.
- Omit any section that would be empty.

### The parent of a complex task

```markdown
**Repo:** <owner/name>
**Spec:** <spec url>
**Initiative:** <initiative name> — <initiative url>

Work the subtasks, not this ticket.

## Goal
Two to four sentences: the one outcome its subtasks add up to.

## Done when
What is true once the last subtask has merged — not the union of the subtasks' criteria.
```

Linear lists the subtasks itself, so the description does not.

---

## Step 6: Titles

A verb phrase under ~70 characters — e.g. `Add namespace grant expiry to the reconciler`. Specific enough to be unambiguous in a project list. A parent's title names the outcome.

**No sequence number in a title.** The blocking relations carry the order, and a number would be wrong as soon as a task is added.

---

## Step 7: Show the Plan and Get Approval

**Nothing has been written to Linear yet, and nothing is written until the user says yes.**

Present, in this order:

1. **The scope line** — the initiative or project, the phase and what names it, the assignee, and everything Step 8 will change besides new tickets, each on a line of its own:
   - a project to reopen or create,
   - a label group or a label to create or move, with where it is now, `needs human` included,
   - the view to create, or the one this run reuses, and the link to add to the initiative,
   - a blocking relation or a scope label to add to a ticket that already exists.
2. **The ticket table**, in merge order across all repositories, with a parent just above its first subtask — `#`, title, parent, repository, project, priority, labels, review where Step 4 gives one, size (S/M/L), blocked-by, files it touches. Write out every label on every row, a subtask's too, such as `Initiative › <name>` and `Phase › Phase <n>`. Mark the tasks that already have a ticket, with its ID. Everywhere in the plan, a ticket that does not exist yet goes by its title.
3. **The merge order** in one line: `Add expiry column (org/api) → Show expiry (org/web)`.
4. **Every human step in full**, under the title of its ticket: when it is due, what the person does, and how an agent can confirm it. With none in the whole plan, say so in one line.
5. **The hardest description in full**, and one parent's if there is a parent. Not all of them: the user approves the cut, plus a sample of the writing.
6. **Open questions** — every gap you found in the spec, and how you plan to word the ticket around it.
7. **Anything the spec claims that the code contradicts.**

Then ask a single question: create these N tickets as described, adjust something first, or stop. This one answer covers the repository map, the order, the labels, the human steps, the view, the priorities and the reviews. A review follows from the labels and the priority, so when the user corrects one, change the label or the priority behind it. Under `--dry-run`, stop here regardless and offer to write the plan to a file.

Take revisions and re-present the table and any human step that changed (not the whole plan) until the user approves.

---

## Step 8: Create the Tickets

Only after explicit approval, and only what the plan showed. In this order:

1. **Projects.** Reopen or create the ones the user agreed to, and set no initiative on a new one. To reopen, pick the project status whose type is `started`, never by its name.
2. **The scope labels**, where the plan creates or moves something. Create a missing group first, for the whole workspace and not for one team, with one label allowed on a ticket. Then create the label in that group, or move the existing label by making the group its parent. A move keeps the label on the tickets that carry it, so never merge or delete a label instead. Read the label back, and go on only when it shows `<group> › <name>`.
3. **The `needs human` label**, where the plan creates it: for the whole workspace, in no group, with the description from Step 2e.
4. **The initiative's view**, once its label exists, with the values from Step 2f. Then add the view's URL to the initiative's links, and leave its other links as they are. Do only the part the plan showed as missing.
5. **The tickets**, blockers before what they block, and a parent before its subtasks. Set team, project, title, description, assignee, labels and priority on each, and attach the spec's URL as a link titled "Spec". Set the parent on a subtask, and set its project and its full list of labels too, because it takes no label from its parent. Set the blocked-by relations at creation where the tool allows it, else in a second pass, which also adds the relations missing from tickets that already existed. Add the scope label to each existing ticket the plan named. In each description, put the ID in place of the title of every ticket that already exists.

**Read the first ticket back before you create the second, and the first subtask before its sibling.** Compare the **Spec** line, the attached link, the project, the labels and the parent with the plan. When Linear changed or dropped one, stop, report it, and ask how to go on.

Tool notes that will otherwise cost a retry:

- **Pass labels by ID.** A grouped label can come back as `Risk › high risk`, and a name alone can be ambiguous.
- **A label field can replace the entire label set** when you update a ticket, or only add to it. Read the tool's schema and use the form that adds. Where there is none, pass the full intended list, with the labels the ticket already has.
- **Descriptions take literal newlines**, not `\n` escape sequences.

**If a create fails partway through,** stop and report exactly which tickets exist and which don't. Do not retry the whole batch blindly. A create that timed out may still have landed, so look for it first.

---

## Step 9: Verify and Report

Fetch every ticket this run created or changed again, and on a run with a scope label every other ticket in the table too. Confirm, before reporting success:

- each one exists in the project of its own repository,
- each subtask has the right parent, and no other ticket has one,
- assignee, priority and labels are the ones in the approved table,
- the **Repo** and **Spec** lines are in every description, and the spec link is attached,
- the blocking relations match the approved table,
- each ticket the plan gave human steps has them in its `## Human steps` section and shows `needs human`, and no other ticket this run created shows it,
- every ticket in the table shows each scope label, each subtask included, except a ticket the user chose to leave as it is,
- on an initiative run, the view lists every ticket that shows the initiative's label and is not canceled, and the initiative links to the view exactly once.

**Repair a missing scope label:** add it, and read that ticket again. For a ticket that shows a different label of its group, ask as Step 2g does.

Then print a final table in merge order: identifier · title · repository · URL · blocked-by. On an initiative run, print the view's URL below it. Follow it with:

> Next: `/fix-linear <ID>`, started in `<owner/name>`.

Name the first ticket that nothing blocks, and never a parent. **On a run with a phase label, print `Next: /next-task <initiative or project>` instead**, because an earlier phase can still be open. Where the plan has a parent, add that the `/fix-linear` run that merges its last subtask closes it. After a last subtask merged by hand, the user closes it, unless the team closes parents automatically.

---

## Important Rules

1. **One write phase, gated.** Steps 1–7 touch nothing. If the user never approves, nothing exists in Linear.
2. **The user confirms the repository map once per run**, as part of the plan.
3. **One repository and one MR per ticket, no exceptions.** Only a parent has no MR.
4. **Never invent spec.** Silence becomes an open question in the ticket and a question to the user — never a confident-sounding fabrication.
5. **The spec link on every ticket**, in the description header *and* as an attached link. A ticket read in isolation must be able to reach its context, and a rerun finds it by that link.
6. **Ground every ticket in real paths** unless `--shallow`, and say when you didn't.
7. **This skill writes no code and creates no branches.** It produces tickets. Implementation is `/fix-linear`'s job.
8. **If a ticket description would tell the implementer to write a comment in the code, delete that instruction.** Explanation belongs in the MR description, and the repo-wide rule forbids agent-written code comments.
