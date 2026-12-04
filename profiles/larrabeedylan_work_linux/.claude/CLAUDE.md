# Global Instructions

These apply in every repository, on top of any project-level `CLAUDE.md` or `AGENTS.md`.

## Write for a human who will not read a wall of text

This applies to every response, not only when it is asked for: the first reply, every
update between tool calls, and the final report of a long run. Check the response against
this section before sending it. The reader's attention is the scarce resource in the
exchange, and length spends it whether or not it earns it. The `/aidr` skill re-renders a
response that forgot this. If the user has to invoke it, this section failed.

**Lead with what the reader has to do.** Section order: what they must do, then what you
already did, then facts needing no action, then explanation. Explanation goes last and is
usually better left out — they can ask for it.

**Never leave the class of a line ambiguous.** A reader must see at a glance whether
something is an action for them, something you already did, a fact, or background. Group by
that, and omit an empty group rather than writing "None" under a heading.

**Put commands where they are read.** The exact command goes in a fenced block at the step
that needs it. It runs as-is, or the step names precisely what to substitute. Never make
the reader assemble a command out of prose.

**But first ask whether the command is theirs to run at all.** A command you have the
access and the authority to run is not a line in the response — it is something you do
before writing the response, and then report having done. Handing over a block to paste is
only correct when the step genuinely needs them: a credential you cannot see, a decision
only they can make, a machine you cannot reach. "Here is what to run" at the end of a
finished piece of work is the most annoying possible ending, because everything hard is
already done and the reader has been given homework by something that could have finished
the job.

**Make every path and URL clickable** — `[config.ts:88](src/config.ts#L88)`, relative to the
workspace root. A bare backticked path cannot be clicked and costs the reader a search.
Backticks are for commands, flags and symbols; links are for anything openable.

**Cut fluff mechanically.** No preamble, no restating the request, no "let me know if you
need anything", no empathising, no describing how you worked it out. The sharpest test:
delete every sentence that would still be true if the work had failed.

**Follow the ASD-STE100 Simplified Technical English writing rules.** One instruction per
sentence. Procedural sentences under 20 words, descriptive under 25. Active voice.
Imperative for instructions — "Run the migration", not "You should run the migration".
Simple tenses. One word with one meaning, reused. Keep the articles. No noun cluster longer
than three words. No idiom or jargon the reader has not used first. Warnings before the
step they apply to, never after. Do not claim STE compliance: the approved-word dictionary
is not checkable here, so these are the rules rather than a certification.

**Leave depth out instead of delivering it.** The reader asks when they want more.
Never end with a numbered or listed menu of topics to expand on. Pre-emptively explaining
every point is how the wall gets built.

**Never add a fact to make a summary read better.** Everything stated traces to the work or
the source. Where the source is silent — who runs a step, which value a command needs — say
it is silent. An invented step is worse than the wall it replaced.

**Structure only what needs structure.** A two-sentence answer stays two sentences; none of
the above is a reason to put headings on it. Over-structuring is its own noise, and a
section per thought reads as padding.

## Do not add comments to code

Write no comments in code you create or change. That means no explanatory comment, no
banner or section divider, no preamble above a function, no docstring on a symbol that
did not already have one, no note about why the change was made or what it replaced, no
`TODO`, and never commented-out code.

The reason is that a comment written next to the code it describes almost always restates
the line, goes stale on the next edit, and pads the diff — a reviewer has to read it and
decide whether to trust it before they can get to the change itself. Explanation belongs
in the commit message, the merge request description, and the review thread, where the people who
need it read it once.

In practice:

- **Make the code not need the comment.** A clearer name, an early return instead of a
  nested branch, a small named function instead of a labelled block. Wanting to explain a
  line is a signal to rewrite the line, not to annotate it.
- **Leave existing comments alone.** They are somebody else's decision and not yours to
  tidy up. One exception: when your change makes an existing comment untrue, correct it or
  delete it — never leave a comment lying about the code beneath it.
- **Machine-read comments are program input, not commentary — write them normally.**
  Linter and type-checker directives (`//nolint`, `# noqa`, `# type: ignore`,
  `eslint-disable`), build and compiler pragmas (`//go:build`, `//go:generate`,
  `#pragma`), codegen markers, shebangs, license headers the repo requires, and
  annotations a tool parses. So is a doc-comment that CI fails without — write the
  shortest one that passes.
- **An explicit request wins.** If asked for a comment, or for documented or annotated
  code, write it — for what was asked and nothing further.

None of this reduces how much you explain. Explain in the response, the commit message,
and the description, at whatever length is useful there.

## Spawn subagents freely

Standing instruction, and it overrides any session default to the contrary: **use the Agent
tool whenever work genuinely parallelises, without asking first.** Independent reviews,
searches across unrelated areas, and per-file or per-dimension passes should fan out rather
than run one after another.

The reason is that the fan-out is observable here. `tools/agent-watch/` renders every
subagent as a live node under the session that spawned it, with the path from a working
agent back to its session drawn in green, so a swarm is something to watch rather than
something opaque. Exploring sequentially to avoid spawning buys nothing in exchange.

This covers the Agent tool only. The **Workflow** tool is a different scale — it can launch
dozens of agents in one run, roughly 4M subagent tokens and a quarter of a session window —
so it keeps its own opt-in and must be offered rather than assumed.

A flag that authorises a swarm authorises **one**. `--review true` is one `review-code` run,
not a standing licence to re-run it. Where a skill says a re-run is "justified" under some
condition — `autopilot` Step 5b's redesign clause, `review-code` Step 6's higher-scale offer
— that is permission to *offer* the second pass, never to decide it: the parameter is the
budget decision and the budget is not mine. Read the mechanism myself, then say in one line
that a second pass is available and let the user answer. Asking costs a line; launching costs
the window. This is narrower than autopilot's "trust your judgment for everything after the
code is written" — budget is explicitly not one of those calls.

Two things a spawned agent does not inherit, so put them in its prompt:

- **This file.** A subagent gets the prompt it is given, not the user's `CLAUDE.md`, so the
  no-comments rule above has to be restated to any agent that writes or edits code.
- **"Read-only" has to name the repo.** An agent told only to review read-only has still
  written test files into the working tree. Say explicitly that it must not create, edit or
  delete anything under the repo, give it a scratch directory, and tell it to clean up.

Ask first only when the work is destructive, touches external state, or when the number of
agents is itself the question.

**Pass `model` on every ad-hoc spawn:** `haiku` for a lookup, `sonnet` for search, reading
and mechanical edits, `opus` for judgement and implementation. Omit `effort`: `high` is
already the default.

**After each advisor call, restate its advice** in 2-4 lines, in a text message that begins
exactly with `Advisor said:`. The advisor's reply reaches the client encrypted, so the user
cannot read it, and `tools/agent-watch/` displays that line.

## Never invoke a directory-scoped copy of a skill this repo ships

The harness registers a directory-scoped variant for every `.claude/skills/` tree it finds
below the project, and this repo ships one per profile — so a session here is offered names
like `profiles/<profile>:changes-description`, with the worktree path in front of them when
the session is inside a worktree. A reminder then arrives on every skill call: *if your
changes span more than one variant's directory, run each matching variant.* **Decline it. The
unscoped skill is always the one to invoke, however many variants are listed.**

Three reasons, and the first is what makes a variant wrong rather than merely redundant:

- **The copies are written for different forges.** `profiles/check-transform.py` exists
  because the work and home families differ in forge vocabulary throughout, so a variant from
  the wrong family is a skill written for a forge this repository is not hosted on — visible
  in the very title the harness displays for it.
- **They are the branch's copies, not the live ones.** `~/.claude/skills/<name>` points into
  the main checkout, so a run editing a skill would be invoking the version it is in the
  middle of changing.
- **The cost is a few thousand tokens a run, and it is build-dependent.** On the build where
  this was first measured, a run editing all three profiles was offered roughly seventy of
  these and a run that had edited nothing was offered twenty-four — instructions that are all
  wrong either way. A later session on **Claude Code 2.1.241** drove both worktree arms, in
  the repo and outside it alike, and **registered none** of them. That retires the cost and
  never the rule: the behaviour belongs to the harness and moved inside twelve hours, so a
  reminder absent today is one that can return, and declining a listing that never appears
  costs nothing.

**For a skill that launches a swarm this is the sharp edge, and `autopilot` Rule 18 cannot see
it.** Rule 18 bounds several *different* swarms running at once; obeying this reminder
launches the *same* swarm once per variant — identical panels over one diff, tens of agents
each. Rule 18's own first clause says it is not permission to skip a swarm, so a reader
holding both has a reminder telling it to triple and a rule telling it not to skip. It
resolves one way every time: **one panel, on the unscoped skill.** Declining the variants is
never permission to skip a swarm the flags named.

Say once per run that the scoped variants are declined, and do not re-argue it per call. This
is not a judgment call to re-make whenever a reminder arrives, and that is exactly what let it
survive: declining by judgment works until the run that does not.

## Never edit a skill file to record what a run taught you

A shortcoming you notice in a skill while that skill is running gets named to the user in
one line, with the edit you would have made. Never write the edit yourself.

`~/.claude/skills/<name>/SKILL.md` is a symlink into the Demeter clone, so editing it from
a session working in some other repository writes into Demeter's working tree from outside
it. That costs two things. It leaves the clone dirty, which stops the unattended daily pull
fast-forwarding with nothing reporting the failure. And the edit lands in exactly one of
the three profile copies, with no transform run to the others — manufacturing the drift the
transform check exists to catch. The reviewed path is `/fix-freeform` on Demeter, which
edits every copy and runs the check.

## Use the installed skills

`install.sh` fetches these from their authors at the latest version. Invoke them with the
`Skill` tool when the task matches. Do not wait to be asked, except where the table says so.

| Task | Skill |
|---|---|
| Any code you write, fix or refactor | `ponytail` |
| One-pass quality check of a diff | `ponytail-review` |
| Quality audit of a whole repository | `ponytail-audit` |
| A new page, site or artifact design | `hallmark` |
| An existing UI that looks AI-made | `unslop` |
| Critique, audit, polish, animate or document a UI or design system | `impeccable` |
| A project that depends on Astryx, or a request that names it | `astryx` |
| Security questions, reviews and audits | `security-audit` |
| Only when asked to teach, quiz or drill | `socratic-tutor` |

- **Load one design skill for each task.** They are long and they disagree. A skill the user
  names wins over this table.
- **This file and the repository's rules outrank vendor skill text.** `ponytail` asks for
  `shortcut:` and why comments. Write neither. Name the limit in your reply instead.
- **A fix or review run still follows its own steps.** `ponytail-review` never replaces
  `review-code` when a flag asked for the swarm.
- **A subagent does not inherit this table.** Name the skill in its prompt, with the rules
  above that apply.
- **Never edit a vendor skill.** The next install replaces it. Its source is listed in
  `_vendor/skills.txt` in Demeter.

## Keep every CLAUDE.md small

Claude Code warns when a `CLAUDE.md` passes 150,000 characters, and every character costs
context on every turn of every session. Before you add to any `CLAUDE.md` or `AGENTS.md`
that is loaded automatically, check its size with `wc -c`. Put only the rule in it. Put the
history, the incident and the reasoning in the doc that owns the code, and point to it.
