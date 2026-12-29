---
name: refine-brief
description: Turn a stream of consciousness, a pile of notes or a rough brief into a clear brief in Linear, and split it into one brief for each phase when it is too big for one spec. Asks only the questions that change the scope or the order. Use when the user says refine this brief, clean up these ideas, turn my notes into a brief, break this into phases, or runs /refine-brief. To design one brief in detail, use spec.
---

# Refine Brief — Turn Loose Ideas into Briefs

Take what somebody typed as it came to mind, and return **a brief that `/spec` can start from**: one brief, or an overview and one brief for each phase.

A brief says **what** is wanted, **why**, and **how somebody will know it is done**. It does not design. Choices about how to build go to `/spec`, as questions.

This skill writes no code, no file in any repository, no ticket and no git state, and it creates no project and no initiative. **It writes nothing to Linear before the user approves the drafts.**

**Parameter:** `$ARGUMENTS` — an optional target, then the source.

| Argument | Meaning |
|---|---|
| *(everything left after the target)* | The source: a Linear document URL, a file path, or the ideas themselves. With nothing left, ask for it and stop. |
| `--project "<name or URL>"` | The Linear project that gets the briefs. |
| `--initiative "<name or URL>"` | The Linear initiative that gets the briefs. |
| A Linear project or initiative URL on its own | The same target without the flag. `/project/` or `/initiative/` in its path says which kind it is. |

With no target, a source that is a Linear document names it: its parent, when that is a project or an initiative.

**Find every Linear tool by keyword**, never by a remembered name. Search `ToolSearch` for `+Linear document`, `+Linear project` and `+Linear initiative`, for `+Linear retrieve entities` to read one, and with `max_results: 10` for `+Linear update document` and `+Linear update initiative` to change one. **Never use a tool for an "initiative update"**, which posts to the whole workspace. With no Linear connector, show the drafts in the reply and write nothing.

## Step 1: Read Everything

1. **Settle the target.** With none, offer the closest projects and initiatives of both kinds and ask which one gets the briefs. When none fits, go on, and leave the drafts in the reply at the end.
2. **Read the whole source.** For a target, read its live documents and its description too, and skip a trashed document. One with a `Goal`, a `Done when`, lines marked **Decided** or **Assumed**, and no `Requirements` is a brief of an earlier run, and its overview is the one with the table of phases. One with `Requirements` is a spec. Any other text of the user is their notes.
3. **Follow what the source points at, one level deep**: a note, a file path, a link, a repository or an earlier brief it names. Say which one you cannot read.
4. **List every item of the source** in a file in the session scratchpad, one line each, in the user's words. A thing said twice is one item. A question the user asked is an item. **This list is the check for Step 5: no item may vanish.**

## Step 2: Check the Facts

Spawn agents with the `Agent` tool, `subagent_type: "general-purpose"` and `model: "opus"`, one for each unrelated area, and one only for a small source. Each prompt restates:

- the items of its area, and the absolute path of every repository involved;
- where to look: those repositories, and the web for each product, tool or device the items name. A search carries no name, address or other private detail from the notes;
- it is read-only: it creates, edits and deletes nothing under those repositories, makes no git write but `git fetch`, and writes nothing to Linear. It gets a scratch directory under the session scratchpad and cleans it up;
- it runs `git fetch origin` first, and reads a checkout that is behind through `git show origin/<default branch>:<path>`;
- after any advisor call, its next tool call is `Bash` with the command `true` and a `description` of up to 1,000 characters that begins exactly with `Advisor said:` and says what the advisor recommends, why, and what it warns about, and its report carries each such line verbatim;
- what to return: what exists today, what each item depends on, each risk that could stop an item, and each place where the source is wrong or out of date. Each fact comes with its file and line or its link.

Ask for the facts that change the scope or the order, not for a design. **Where the `Agent` tool is unavailable, do the work inline** and say so in one line.

## Step 3: Question the User

Say what you understood and what you found, in a few lines. Then draft each question by section 3 of `~/.claude/skills/spec/questions.md` and ask by its section 4, with a cap of **10**. Write each answer into the file of Step 1 as it arrives.

**Ask only what changes the scope, the phases, their order or what done means.** Typical gaps are the goal behind a tool the user named, what is wanted first, what is only an idea for later, a limit on money, time or hardware, and two items that conflict. Every question about how to build goes into that brief's **Questions for the spec**, and is not asked.

- A user who says a topic is new to them gets the term and the consequence of each option explained in the question.
- A question in the source gets an answer, in the reply or in a brief.
- The target of Step 1 and the phases of Step 4 do not count against the cap.
- With nobody to ask, ask nothing and mark every proposal **Assumed**, the phases included. Show the drafts and the questions you would have asked, and stop.

## Step 4: Cut the Phases

**Keep one brief** when one `/spec` run can settle it: a spec of one to two pages, with at most eight requirements by your estimate. Do not split to look thorough.

**Split it** when its spec would be longer than that, or when a part waits on something outside the work, such as a purchase, and the rest can go ahead without it.

Then cut so that:

- there are as few phases as possible. Join two related ones when one `/spec` run can settle both, even when each is useful on its own;
- each phase ends with something a person can use or see;
- each phase waits only for earlier ones, and riskier or blocking work comes as early as its value allows;
- one `/spec` run can settle each phase;
- a phase that already has a brief or a spec keeps its number and its document;
- an idea the user wants only some day becomes a `Later:` brief, not a phase, or only a `Later` row of the phase table when there is little to say. It never disappears.

**Show the phase table and get it agreed before you write the briefs**, because a different cut rewrites all of them. The columns are the phase, what it ends with and what it depends on. Ask with the options `Use these phases` and `Change something`.

## Step 5: Draft

Read `~/.claude/skills/refine-brief/templates.md` and write the drafts by it, each in its own file in the session scratchpad. The first line of a file is the title. It becomes the document's title in Linear, and is left out of its text.

- **Decided** marks only what the user said or chose. **Assumed:** marks everything you propose. A recommended answer nobody gave is Assumed, and so is anything the notes only wonder about, with a question mark or an "I think".
- **Plain words.** Explain each technical term the first time it appears in a document.
- **Every fact comes from the source, an answer, the code or a link.** What is not known is written "not known". Invent no number, date or hardware detail.
- **Never copy a password, a token or another secret out of the notes.** Say where it is kept.
- Fix a slip in the source, such as a wrong model name, when another source proves it, and say so in the overview or the reply. Without that proof, ask, or write "not known".
- Each brief stands alone. A reader needs no other document except those it links.

Then check the item list of Step 1 against the drafts. Every item is in a brief or the overview, out of scope with a reason, or answered.

## Step 6: Get Them Approved

Show one brief in full. After a split, show the overview in full, and for each brief its goal, every **Assumed** line and a link to its draft file.

Then ask one question that names the titles, the destination and each document an update replaces, with the options `Approve` and `Change something`. Anything but a clear approval is a revision: change the drafts, show what changed, and ask again.

## Step 7: Write Them to Linear

**Only after `Approve`.**

1. Create one document for each draft, with the icon `:memo:` and the target as its parent, never the workspace, a team or personal documents. Create the phase briefs first, then the overview, with their Linear links in place of the draft files.
2. **Update a brief or an overview of an earlier run in place, never beside it.** Read it again first. When it no longer holds what you read in Step 1, show the difference and ask.
3. **A create that fails or times out may still have landed.** Look for the document before you try again.
4. Read each one back and compare the title, the parent and every section with its draft. Linear rewrites bullets, table rules, escapes and link addresses, and none of that is a difference. Correct a real one once, and report one that remains.
5. **Never delete, trash or replace the user's notes**, a rough brief they wrote themselves included. They are the only record of what the user first said.
6. **Fill an empty initiative description, and never replace one that has text.** Read the content and the short description by name, because a default read leaves them out, and read them again right before the write. Write `## Why`, `## Done when` and a link to the overview or the brief, at most 200 words, and one sentence of at most 255 characters for the short field. Show both in Step 6, so that the one approval covers them.

## Step 8: Hand Over

Give the link of the overview or the brief, what is still open and what you assumed that matters most. Then the command for the first brief, with the link and the target filled in:

```
/spec <brief title and url> --initiative "<name>"
```

Use `--project` for a project. **Run one phase at a time**: spec it, `/plan-tasks` it, build it with `/next-task`, then spec the next, so that each spec starts from what the last phase taught.
