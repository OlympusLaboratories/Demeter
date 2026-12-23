---
name: spec
description: Work out a larger design decision before anybody builds it — investigate the code, question the user one point at a time, then record the outcome as a lasting design document in Linear, with requirements, acceptance criteria, the options and the decision. Use when the user says spec this out, write a design doc, help me decide how to build this, which approach should we take, think this architecture through with me, or runs /spec. For a change that is ready to build, use fix-freeform or fix-linear with --spec instead.
---

# Spec — Question a Design, Then Record the Decision in Linear

For a decision that is bigger than one change and belongs to no fix run. The deliverable is **one Linear document, attached as a resource of a project or an initiative**: the context, requirements with acceptance criteria, the options, the decision and why, and an outline of the work.

This skill writes no code, no file in any repository, no ticket and no git state. **It writes nothing to Linear before the user approves the draft.**

**Parameter:** `$ARGUMENTS` — an optional target, then the topic.

| Argument | Meaning |
|---|---|
| *(everything left after the target)* | The topic. Required: if nothing is left over, ask what needs deciding and stop. |
| `--project "<name or URL>"` | The Linear project that gets the document. |
| `--initiative "<name or URL>"` | The Linear initiative that gets the document. |
| A Linear project or initiative URL on its own | The same target without the flag. `/project/` or `/initiative/` in its path says which kind it is. Take it out of the topic. |

With no target, Step 3 asks. With two, ask which one.

## Step 1: Investigate

1. **Restate the decision in one sentence** and show it to the user. The topic is usually a solution ("move the queue to Redis"); the decision is what it is meant to solve.
2. **Look for a document that already covers it**, in Linear with the tools **Step 4** describes and in the repository's own docs. Name what you find, with its link. Decisions it settled are not asked again, and Step 3 offers to update a Linear document instead of adding a second one.
3. **Spawn one agent to investigate and draft**: the `Agent` tool with `subagent_type: "general-purpose"`, `model: "opus"` and `name: "designer"`. Its prompt restates what a subagent does not inherit:
   - The topic, your one-sentence decision, the absolute path of every repository involved, and what item 2 found.
   - It is read-only: it creates, edits and deletes nothing under those repositories, makes no git write, and writes nothing to Linear. Give it a scratch directory under the session scratchpad, and tell it to clean up.
   - It checks that each checkout is current before it trusts it: `git fetch origin`, then `git rev-list --count HEAD..origin/<default branch>`. On a checkout that is behind, it reads through `git show origin/<default branch>:<path>`.
   - It reads `~/.claude/skills/spec/questions.md` and follows sections 1 to 3, with a cap of **10**. It returns the facts it found, each with its file and line or its source, the options worth weighing with what each one costs, and its draft questions. It never asks the user.
   - After any advisor call it writes a text message that begins exactly with `Advisor said:` and restates the advice in 2-4 lines. Its report carries each such line verbatim.

When its report carries an `Advisor said:` line, repeat it as a text message of your own that begins with `Designer's advisor said:`. **Where the `Agent` tool is unavailable, or this skill already runs inside a subagent, do its work inline** and say so in one line.

## Step 2: Question the User

Tell the user what the investigation found, in a few lines, before the first question. Then ask by section 4 of `~/.claude/skills/spec/questions.md`, with a cap of **10**.

**Ten and not five, because a design rests on more open points than one change does.** It stays a ceiling: stop as soon as no answer left would change the decision.

Append each question and its answer to one file in the session scratchpad as it arrives, because a long round can outlive the context it started in.

Then send every answer to `designer` with `SendMessage`, in one message, together with the questions it must settle itself. Load that tool with `ToolSearch` (`select:SendMessage`) first. It returns the draft.

**With nobody to ask, ask nothing**, carry each draft question into the document's open questions with its recommended answer, show the draft, and stop. Nobody can approve it, so Step 4 never runs.

## Step 3: Show the Draft and Get It Approved

The document has these sections, in this order:

```markdown
## Context
What exists today, what is wrong with it, and who it affects.

## Requirements
1. **<one behaviour that must hold>**
   - <one acceptance criterion>

## Options
### <option>
What it is, what it gives, what it costs.

## Decision
The option chosen, why it won, what is given up, and what would reopen the question.

## Work outline
1. **<a part that can ship on its own>** — the area of the code, what changes there, and what it waits for.

## Open questions
- <what is still unsettled, and the answer assumed until it is>
```

- **Write it for somebody who has not seen the code and was not in this conversation.** Plain words, no padding, one to two pages.
- **Requirements follow section 5 of the question rules.**
- **Every fact comes from the code, a named source or an answer.** A cost or a number that is not known is written "not known".
- **Keep the user's decisions apart from yours.** What rests on a recommended answer goes under **Open questions**, never under **Decision** as settled.
- **The work outline is what `/plan-subtasks` cuts tickets from**, so give every part, in order, with what it depends on. Leave out estimates nobody made.
- **Leave out an empty Open questions section**, and any note on how the document was produced.

Show the whole draft in your reply. Then settle the destination. With no target, look up the matching projects and initiatives and ask with `AskUserQuestion` which one gets the document, offering the closest matches of both kinds. Where Step 1 found a Linear document on this decision, updating it is one of the options. Resolve the name or the URL to one project or initiative and its UUID before the approval, and ask when a name matches several.

Then ask for the approval in a question of its own that names the document title and the destination, with the options `Approve` and `Change something`. Anything but a clear approval is a revision: send it to `designer`, show the new draft, and ask again.

## Step 4: Write It to Linear

**Only after `Approve`.**

**Find the tools by keyword, never by a remembered name**, because the Linear connector has renamed its tools before. Search `ToolSearch` for `+Linear document`, `+Linear project` and `+Linear initiative`, pick the tool whose description matches the job, and follow its schema.

1. Create one document with the approved title and text, and set its parent to the target. The tool was `CreateDocument` when this was written, with `parent: {type: "Project", id: <uuid>}` or `parent: {type: "Initiative", id: <uuid>}`. An approved update replaces the text of the existing document instead, and leaves its parent alone.
2. **Read it back** and compare: the title, the parent's type and ID against the target, and every section, with no text cut off. Correct a difference once with the update tool, and report one that remains.
3. **A create that fails or times out may still have landed.** Look for the document before trying again, so that no second copy appears.

**The parent is a project or an initiative by default.** Never create the document at the top level of the workspace, in the user's personal documents, or on a team, an issue, a cycle or a release, unless the user asks for that place. A target that cannot be resolved is a question to the user, never a reason to pick one of those.

**No matching tool, or a connector that is not authorized, ends the run here.** Say which it is, leave the draft in the reply, and write nothing. A file in the repository or a published page is not a substitute, because the document has to last and to live where the work is planned.

## Step 5: Hand Over

Give the user the document's link and what is still open. Then the next step, with the link filled in twice, because the one document holds both the design and the work outline:

```
/plan-subtasks --design <document url> --impl <document url>
```
