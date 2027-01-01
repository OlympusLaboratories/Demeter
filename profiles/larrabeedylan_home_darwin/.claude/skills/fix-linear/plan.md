## Step 4: Plan the Implementation

**Start only when the checkpoints of Steps 1d, 3f, 3g and 3h are satisfied**: the ticket is open or the user confirmed working a closed one, and you have stated what the related tickets, the spec, any Notion pages and the initiative contribute, or what could not be loaded.

**The plan gate is not waivable, and the size of the change is not a reason.** Whether an approach needs the user's eyes is their judgement. Only the **user** opens it without an answer: `--approve-plan true` approves the finished plan in advance, and a waiver, which means no plan, is ticked `plan=skipped:<reason>`, on their word, never yours. **Never turn `--approve-plan` on yourself**, however simple the change looks. `run-checklist.py tick` refuses the later items while `plan` is `pending`.

**Never call `EnterPlanMode` or `ExitPlanMode` in this skill**: both leave an unattended run stopped on permission prompts. Plan in the session's own mode, then gate on `AskUserQuestion`.

**Steps 4 and 5 run in one implementer agent, because this session runs on Sonnet.** Spawn it once, before exploring: the `Agent` tool with `subagent_type: "general-purpose"`, `model: "opus"` and `effort: "xhigh"`, and `name: "implementer"` only where the tool has a `name` field. Its prompt restates what a subagent does not inherit:

- The worktree's absolute path, and the ticket with the Step 3f, 3g and 3h context.
- Every human step from Step 1e that is still open. A plan step that depends on an open `Before start` step says so in its `detail` and comes last, and the implementer never starts it before this session says the step is done. An `After merge` step goes in `after_merge`, and a `Before merge` step in `approving`. The plan page is public, so name each step in plain words, with no account name, console address or value.
- Until the approval message it creates, edits and deletes nothing under that worktree. Give it a scratch directory under the session scratchpad, and tell it to clean up.
- It explores, then returns the plan as one JSON document in the shape `~/.claude/scripts/render-plan.py schema` prints, with open questions in `questions` and every default it took for the user in `decisions`. It never publishes, asks the user, ticks the checklist or pings.
- When the work changes no file in any repository, the plan leaves out `files`, the `files` of every step, `branch`, `base` and `branch_mode`, and `verification` lists every check that must pass before the ticket closes.
- Whether `--spec` is on. When it is, it returns its draft questions first and the plan after the answers. When it is off, the plan carries no `requirements` field.
- Whether `--approve-plan` is on. When it is, nobody reads the plan before the work starts, so `questions` also names every step that cannot be undone or that costs money, apart from the merge and the infrastructure apply.
- It makes no git write: no commit, push, stage, stash, checkout or merge. `git fetch` is allowed.
- It stops only a process that it started itself, by the process ID or task ID it got at the start. It never uses `pkill`, `killall` or an ID found by name or pattern: other runs work on this machine at the same time, and their processes match too.
- It writes no code comments, by the rule in `~/.claude/skills/fix-linear/build.md`, and it invokes the `ponytail` skill.
- It reads `~/.claude/skills/fix-linear/explore.md` before it explores, and `~/.claude/skills/fix-linear/build.md` before its first edit, and follows them. It reads each one again after its conversation is summarized. When the isolation guard refuses a command, it reads the guard entries in `~/.claude/skills/fix-linear/worktree.md`. The spawn, publish, gate and task-list instructions in that folder are this session's, never its own.
- It reports a credential failure, or a step that must leave the worktree such as the scratch-`HOME` installer run, with the exact command and output, and never works around either. When a command fails with `Config files in <path> are not trusted` and `<path>` is inside the worktree, it runs `mise trust <path>` without asking and reruns the command.
- After any advisor call, its next tool call is `Bash` with the command `true` and a `description` of up to 1,000 characters that begins exactly with `Advisor said:` and says what the advisor recommends, why, and what it warns about. A text note there is stored as a summary, and the words are lost. Its report carries each such line verbatim.

**Keep the agent ID that the spawn returns, and send every message to that ID, never to a name.** Some sessions have no `name` field, and a name can move to a newer agent. Record the ID in the same turn, because a summary can drop it:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'plan=in-flight:the plan from the implementer' --run implementer=<agent ID>
```

**When `plan` is already `done` or `skipped`, tick it in that state instead**, such as `plan=skipped`: `in-flight` would drop the user's waiver and close the gate again. The ID is internal, so never show it to the user. The script leaves it out of the published page.

This session keeps the checklist, the plan publish, the gate question, the task list, the re-auth gate, and every git, forge and CI step. Load `SendMessage` with `ToolSearch` (`select:SendMessage`), and send every revision, the approval, and each resume to the implementer, at the ID in `run.implementer` of the items file. **Spawn a fresh one only when there is no ID there, as on an older run, or when a send to it returns `"success":false`**: a queued message is not a failure. Give it the same prompt plus the checklist's `plan_page` URL, the current diff and the message that you could not send, and record its ID the same way. Never implement inline on that account. When it reports the work done, read `git diff` yourself, and repeat each `Advisor said:` line in its report, word for word, in a `Bash` call with the command `true` whose `description` begins with `Implementer's advisor said:`. **Exception:** inside a subagent, or without the `Agent` tool, do Steps 4 and 5 inline and say so in one line. Read `explore.md` before you explore and `build.md` before you edit, as the implementer does.

**Nothing is created or modified before the plan is approved**: no Edit, no Write, no `git` command that changes state, no install, no network write.

**Under `--spec true`, the question round comes before the plan.** Its rules are in `~/.claude/skills/spec/questions.md`, and the cap here is 5.

1. The implementer explores, follows sections 1 to 3 of that file, and returns its findings with up to 5 draft questions and no plan. Where no gap earns a question, it says so and returns the plan.
2. This session ticks `'plan=in-flight:your answers to the spec questions'` with `--publish`, then asks by section 4.
3. Append each question and its answer to `~/.claude/pause-state/<repo>--<branch>.spec.md` as it arrives, each `/` in the branch written as `-`, and name that file in the pause state's `next_action`. The first answer replaces a file an earlier run left there.
4. Send every answer to the implementer in one message, with the questions it must settle itself. It returns the plan with its `requirements` field written by section 5, and lists each question it settled itself in `decisions`.

**Items 1 and 2 of this step, explore and design, are in `~/.claude/skills/fix-linear/explore.md`.** The implementer does them, and first the check there that the tree is current. Item 3 is yours:

3. **Ask clarifying questions** with `AskUserQuestion` when the ticket is ambiguous or missing details, before finalizing the plan. Under `--spec true` the question round has done this.

<!-- profile-only: home -->
**Note a problem this change does not fix as soon as you see it**, by `~/.claude/skills/autopilot/filing.md`. Tell the implementer to end its report with each one: the file, the line and what shows it.

<!-- end profile-only -->
**A plan needs no commit only when it has no `files` and none of its steps has `files`.** Then open `~/.claude/skills/fix-linear/no-code.md` and switch to that path before you render the plan, unless the run is on it already.

**Then gate on the plan, in this order and in one turn:**

1. Save the implementer's JSON as `<plan>.json` in the scratch directory, and write the output of `~/.claude/scripts/render-plan.py <plan>.json --text` into your reply, unchanged.
2. Render the page with `~/.claude/scripts/render-plan.py <plan>.json <plan>.html`, never by hand. Exit `2` names each field at fault: send those lines to the implementer, and never shorten or reword a refused value yourself.
3. Publish the page and record its URL in one command. **Never pass `--folder` with a name of your own.**

   ```bash
   URL=$(~/.claude/scripts/publish-artifact.sh <plan>.html \
     --purpose plan --expires 7d \
     --title '<the ticket id and the change in a few words>' \
     --description 'implementation plan') \
     && URL=$(printf '%s\n' "$URL" | tail -n 1) \
     && echo "plan_page=$URL" \
     && ~/.claude/scripts/run-checklist.py tick <items>.json \
       'plan=in-flight:approval of the plan' --run plan_page="$URL" --publish
   ```

   - **A `plan_page=` line with a non-zero exit status**: only the tick failed. Run the tick again on its own, with that URL: the whole command mints a second plan page.
   - **Exit status 3 with no `plan_page=` line**: there is no self-hosted store. Publish the same HTML with the **Artifact** tool, and record the link it returns with that tick, run on its own. The tick exits `3` too: follow its `next=` line.
   - **Any other non-zero status with no `plan_page=` line**: say what it printed in one line, then ask with no link. **Never hold the gate open waiting for a link.**

4. Send one line as a message of its own, `Plan: <url>`, and nothing else. A hook refuses the first question when that message holds more than the link and a short label.
5. Call `AskUserQuestion`: one line naming the change, then `Approve` and `Change something`, and nothing else. Anything other than a clear approval is a revision: send it to the implementer.

**Never end the turn between the publish and the question**, and make no tool call between them except that tick and the checklist republish that follows it. The `Stop` hook refuses only the first turn end that leaves a published plan unasked, so do not rely on it. If a plan genuinely needs no question, clear the marker with `~/.claude/hooks/notify.py --gate-clear`.

**A revision replaces the plan page and never publishes a second one.** Read `run.plan_page` from the items file, never from context. Render the revised JSON, and run the same `publish-artifact.sh` command with `--update <the last path segment of run.plan_page>` added, or the first command when `run.plan_page` is empty. Then send the link and ask again, in the same turn. Where the Artifact tool published the page, a plain publish creates a new one, so use that tool's own update form on `run.plan_page`. With the `claude-artifacts` tools that is `get_artifact` on the link, then `publish_version` with its `slug`, its `version` as `base_version`, and the `shared_live` and `artifact_title` values the tool asks for.

**An answer that asks to spec it out turns `--spec` on.** With the flag off, that is `spec`, `/spec`, `--spec` or "help me spec this" in reply to the approval question. Record `--spec` as `true`, run the question round against the plan already written, and have the implementer revise it with `requirements`. Tick `plan=in-flight:approval of the plan` again, then republish and ask as for a revision. **Never invoke the `/spec` skill or write a Linear document for this**, unless the user asks for a design document.

**Under `--approve-plan true`, the flag is the approval, so ask nothing.** A plan is finished only when its `questions` field is empty. Ask each open question first, one `AskUserQuestion` call for each, then get the plan back from the implementer with the answers. Where `AskUserQuestion` is unavailable, stop and report the open questions. After **every** plan publish, a revision included, send the `Plan: <url>` message, then run this in the same turn instead of asking:

```bash
~/.claude/hooks/notify.py --gate-clear \
  && ~/.claude/scripts/run-checklist.py tick <items>.json \
    'plan=done:approved in advance by --approve-plan' 'implement=in-flight:the approved plan' \
    --run plan_page=<the published plan url> --publish
```

That is the approval tick the paragraphs below wait for. **The clear comes first**, because the tick exits `3` where there is no self-hosted store. After a failed publish, say what it printed in one line, omit `--run` and start the work. **On a run already seeded as a stack, tick `implement@1` instead of `implement`**, or the `@<stage>` that the revision changes: a tick that names `implement` exits `1` and records nothing.

When the user approves, tick it with the URL again, and without `--run` when the publish failed:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement=in-flight:the approved plan' \
  --run plan_page=<the published plan url> --publish
```

**When the approved plan carries `requirements`, save their block in the same batch as the approval tick**, over the answers in that file, where Step 6 reads it. Write both paths out in full, with no variable, and each `/` in the branch as `-`:

```bash
mkdir -p ~/.claude/pause-state && ~/.claude/scripts/render-plan.py <plan>.json --requirements \
  > ~/.claude/pause-state/<repo>--<branch>.spec.md
```

**A deferred `--iac` lands here too.** Where Step 2b check 1 left open whether this change reaches `*.tf` files, say which it is in one line. If it does, re-seed with `--iac` by that step's recipe once the approval tick has landed. On a `--branch default` run, then escalate by Step 2b before the first edit, which also moves the saved `--spec` file.

<!-- profile-only: home -->
**A deferred review decision lands here too.** For a ticket that **Decide `--review` from the ticket**, in `~/.claude/skills/fix-linear/context.md`, found unclassified, add the labels and decide `--review` by that section once the approval tick has landed.

<!-- end profile-only -->
**When the approved plan spans several repositories, or has a step only the user can take, put the whole sequence on the run checklist in the same batch as the approval tick**: a stage per change request, its repository on the stage, and every step the template does not seed. The re-seed moves `implement` to `implement@1`:

```bash
~/.claude/scripts/run-checklist.py template <every flag Step 0 passed> \
  --stack '<first member>|<second member>' --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement@1=in-flight:the approved plan' \
  --run 2:slug=<owner/name> --run 2:path=<~/its main checkout> --publish --update <hash>
~/.claude/scripts/run-checklist.py add <items>.json <id> '<what the user does>' \
  --actor user --after <the item it follows> --blocks <the item it gates> \
  --publish --update <hash>
```

- **A member in another repository is a stage with its own `slug` and `path`**: the forge's `owner/name`, and that repository's main checkout, `~`-relative because the page is public. Its branch keeps the derived name, cut from that repository's own default branch.
- **A step only the user can take is `add … --actor user`**: a grant, a console approval, a secret. Your own step, such as a backfill, omits `--actor`. A step found mid-run gets the same `add`, except one in the ticket's `## Human steps` section.
- **`--after` names what a step waits for, and `--blocks` names what waits for it.** A stack already seeds `merge@N` after `merge@N-1`; a member that waits on a deploy instead takes `--run merge@2:after=verify@1`.
- **Take the next step from the page, not from memory.** A user step goes `in-flight` when you ask for it, with what they must do as what it waits on.

Then send the approval to the implementer.

## Next

When the approval is with the implementer, open `~/.claude/skills/fix-linear/build.md` for Step 5. On the path in `no-code.md`, open that file again instead.
