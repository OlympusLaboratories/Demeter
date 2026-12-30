# skills/ — Agent Instructions

## Structure

Each skill is a subdirectory containing a `SKILL.md` file that defines the skill's behavior. Skills are symlinked into `~/.claude/skills/` by `install.sh` and become available as slash commands in Claude Code.

**Every `SKILL.md` starts with frontmatter that carries a `name` and a `description`.** The description says what the skill does and when to use it, and the skill list shows nothing else. `tests/check-skill-size.py` fails a skill without one, and a skill over its size budget. Put a step that only some runs reach in its own `.md` file beside `SKILL.md`, as `autopilot/amend.md` is. Name its trigger exactly.

**`autopilot`, `fix-linear` and `fix-freeform` keep their steps in their own files.** Each `SKILL.md` holds only the rules, the step table and the flags, plus the ways in for `autopilot` and the close-out step for a fix skill, because Claude Code keeps only the start of a skill when it summarizes a session. Edit a step in its own file. End each step file with a `## Next` heading that names the next file: the checks end their last slice there. The implementer agent reads `explore.md`, `build.md` and the guard entries in `worktree.md`, and never `SKILL.md`, so put a rule it needs in one of those or in its brief in `plan.md`. Before you add to a `SKILL.md`, read [autopilot: Why each step is in its own file](../../../../docs/rationale/autopilot.md#why-each-step-is-in-its-own-file) or [the fix skills: Why each step is in its own file](../../../../docs/rationale/fix-skills.md#why-each-step-is-in-its-own-file).

## The `reflect-*` skills

The three `reflect-*` skills ship **only in the two work profiles**, and that is deliberate rather than an oversight. `reflect-week` reads Slack and is the sole producer of the input the other two consume — `reflect-self` reads its weekly reports out of `reflect-self/context/`, and `reflect-peer` reads its per-peer collaboration profiles out of `reflect-peer/context/`. Nothing on a home machine writes either directory, so shipping the consumers there would put two skills in every session's skill index that can only ever report an empty context directory, and a user who reads the listing would reasonably assume they work. `profiles/check-transform.py` carries all three in `PRESENCE_EXEMPT` with that reason, so the absence is *reported* on every drift run rather than silently tolerated, and `install.sh` creates a `context/` directory only for a `reflect-*` skill the profile actually linked.

**Keep a list of unbuilt work out of every `SKILL.md`.** The model reads a TODO list in a skill body as steps, and tries to do them.

## Worktrees

`fix-linear`, `fix-freeform` (when it escalates to `--branch new`) and `fix-feedback` isolate each fix in its own git worktree by default (under `.claude/worktrees/<branch>`), entered via the `EnterWorktree` tool, so multiple non-blocking fixes can run in parallel — one session per worktree. They install dependencies in the fresh worktree and run `mise trust` on its mise config without asking. `autopilot` reclaims the worktree at its Step 10d; cleanup is manual (`git worktree remove`) only when the run did not merge. Pass `in place` / `--here` / `no worktree` in the skill argument to fall back to an in-place checkout. `commit-msg` and `changes-description` operate on the current directory and need no worktree awareness, and `docs-humanize` touches no checkout at all unless its target is a file path. `review-code` does too in its default local mode, but when handed an incoming branch it creates a **detached** review worktree at `~/.claude/review-worktrees/<repo>/<branch>`, outside the repository — never checking their branch out over yours — and leaves removal to you. `autopilot` creates no worktree of its own — it inherits whichever one the fix skill it delegated to set up, and owns that single branch for the whole run. Full guide: `WORKTREES.md` at the repo root.

## Workflow Runs

`changes-description`, `docs-humanize`, `review-code`, and `review-kludge` orchestrate swarms through the **Workflow** tool. `fix-linear`, `fix-freeform` and `autopilot` reach two of them indirectly — `changes-description` always, and `review-code` on the `--review` flag — so a single fix run can leave two run directories behind. Each run leaves a manifest, a script snapshot, and a `journal.jsonl` agent cache under `~/.claude/projects/<slug>/<session>/`. All four **launch and yield**: the tool returns a `wf_…` run id immediately, the skill prints it with the `wfwatch` command, ends the turn, and resumes on the run's completion notification. None of them may hold the session open waiting on a swarm — no `TaskOutput`, `Monitor`, `ScheduleWakeup`, or polling — so the user keeps a free prompt line for the whole run. `workflow-resume` reads all of it through `~/.claude/scripts/workflow-runs.py` (run it with `--help` for its subcommands).

**`review-code` can run without the Workflow tool.** Its provider is `skill-env.sh`'s `review_provider`, unless `--provider` or a fix run's `--review <provider>` names another. For `codex`, `review-code/run-codex.js` runs the same `workflow.js` as a background command, with one `codex exec` call as each agent. It translates the tier `workflow.js` passes, `opus` or `sonnet`, into the model and effort `skill-env.sh` holds as `review_codex_opus` and `review_codex_sonnet`. It launches and yields like the others, and prints a run id too: `wf_codex-…`, the name of its run directory under `~/.claude/review-runs`. That directory holds `journal.jsonl`, with the same `started` and `result` lines as a Workflow's, and a last `ended` line on every exit. It also holds `run.json`, `progress.log`, `result.json` and an `events.jsonl` for each agent. `tools/agent-watch` reads `run.json` and `events.jsonl`. `wfwatch` shows the run, the `Stop` hook reads from the journal whether the run is over, and `workflow-resume` continues it with `run-codex.js resume <run dir>`. It leaves no Workflow manifest, so `workflow-runs.py` does not list it.

Two facts those four skills depend on: a workflow reports `completed` even when agents died mid-run (`agent()` returns `null`, the script carries on), and the resume cache is a **prefix** — a hash chain over agent calls that stops replaying at the first agent with no recorded result. Neither is visible from the report a swarm prints.

## GitLab Data

MR-related skills (`changes-explain`, `fix-feedback`, `reflect-peer`, `reflect-week`) name `~/.claude/scripts/gitlab-api.sh` directly; `autopilot`, `fix-linear` and `fix-freeform` reach it through `skill-env.sh`'s `api_script` instead, which is the form a new skill should copy. In a GitHub repository `fix-feedback` and `changes-explain` each hand over to the `github.md` beside them, a link to the home copy, because their commands are GitLab's. `changes-explain` also hands over for a `github.com` URL in any repository. `scripts/github-api.sh` is a link to the home copy too. Both scripts read their token through `scripts/forge-token.py`, so tokens never enter conversation context. GitHub is `GITHUB_PERSONAL_ACCESS_TOKEN`, one export line in `~/.secrets`, and is required. GitLab is `GITLAB_PERSONAL_ACCESS_TOKEN`, one export line in `~/.secrets`, and is required wherever `gitlab-api.sh` runs. Run it with `help` to get every subcommand and its arguments, generated from the script's own source.

`fix-feedback` is the only one that posts **review comments** through it, and both writes are gated on an explicit yes in chat: Step 3b opens one new anchored discussion per unique review-swarm finding (`create-diff-comment` — body over stdin, so the single-quote rule that governs `reply-to-thread` does not apply; falls back to an unanchored note when the line sits outside the MR diff or the commit is unpushed), and Step 7b replies into an existing thread (`reply-to-thread`). `mr-for-branch` finds the MR when only the branch is known — both its arguments accept `-` to derive the project from `origin` and the branch from `HEAD`. `create-comment` posts one plain comment on the MR, body over stdin; `autopilot` Step 8 uses it to start an infrastructure apply.

## User Data

Some skills accumulate context data that is NOT tracked in git:
- `reflect-week/slack-context.md` — ephemeral Slack threads pasted before each run
- `reflect-self/context/` — weekly self-reports
- `reflect-peer/context/` — per-peer collaboration profiles
- `reflect-self/prompts.md`, `reflect-peer/prompts.md` — review questions pasted per cycle

These files are gitignored, and the paths above are the ones the root `.gitignore` actually names — an entry here that does not appear there is tracking a file somebody will commit by accident. The installer creates the two `context/` directories; the rest are created on first use.

## Skill Environment

Nothing in a skill may hardcode the forge, the AI reviewer's username, the infrastructure
bot, or the artifact store. Every one of them differs between the work profiles and home,
and a skill that bakes one machine's answer in fails silently on the other — grepping for
the wrong bot username finds no threads and reports a clean review. This paragraph names
none of those values on purpose, because it is subject to its own rule: a sentence saying
which profile is on which forge cannot survive the work→home transform, which rewrites the
forge name wherever it appears, so the two copies drift into contradicting each other. Ask
`skill-env.sh`.

`~/.claude/scripts/skill-env.sh` is the seam. It carries this profile's defaults **in its
own code** and merges `~/.claude/environment.json` over them, so a missing or malformed
config degrades to working defaults instead of breaking a run.

```bash
~/.claude/scripts/skill-env.sh check          # everything a skill will see
~/.claude/scripts/skill-env.sh get review_bots
```

**An empty value means the capability is absent on this machine, never "guess at it".**
Empty `review_bots` means treat every non-operational bot thread as real feedback; empty
`iac_bot` disables the apply-before-merge gate; empty `review_job` means a review cannot be
re-triggered and the skill must say so rather than retry something that does not exist.

`environment.json` may also carry a `by_host` object keyed by remote host. In a repository
whose default remote points at a listed host, that host's block is merged over everything
else, empty values included, so one machine can work a second forge while every other
repository reads exactly what it did before. `check` prints a `host:` line when a block
applied, and `get api_script` prints the path with `~` expanded, because `$(...)` never
expands a leading `~`. A `fix_*` key in a block is ignored, because skill defaults belong to
the profile and never vary by forge.

A skill added here that touches the forge, a reviewer, or an artifact store reads these
values rather than naming anything. The example file is committed; the real one is seeded
by the installer and never overwritten.

## Autonomous Runs

`autopilot` is a **mode on a fix skill, not a task of its own** — it cannot be invoked
against nothing, and `/autopilot <ticket or statement>` still routes through `fix-linear`
or `fix-freeform` and inherits that skill's defaults. It composes the ordinary skills
rather than reimplementing them: the fix skill, then `commit-msg`,
`changes-description`, `review-code`, `fix-feedback --autonomous`, `changes-diagram` and
`ping`. Six invariants it must never lose:

- **It waits with the `Monitor` tool, never a sleep or a poll loop.** Several runs may be
  live at once and each blocking one costs a session. Every terminal state must emit a
  line — a watcher that reports only success stays silent through a crashloop, and silence
  is indistinguishable from "still running". A failed poll is a terminal state like any
  other, so it emits rather than being swallowed by `|| true`, and the script is
  smoke-tested with a single pass before it is armed.
- **Review comments outrank CI.** Fixing comments means pushing, and a push restarts the
  pipeline, so handling CI first throws away a whole run.
- **The swarm is launched with the watcher, not after it.** `review-code` and the forge's
  own reviewer read the same pushed diff and neither gates the other, so both start in the
  turn that arms the `Monitor` and the run yields once for both. The swarm runs once per
  run, not once per review round. Whichever run opens a change request also
  passes `--review false` down, so the swarm runs here rather than before the push and
  `fix-feedback` has somewhere to post its findings.
- **It owns no flag but `--merge` and `--max-rounds`, and overrides none.** It is a
  modifier on a fix skill, not a peer: every decision a parameter expresses was already
  made there, `--branch` included. `--review` therefore takes whatever the fix skill resolved, whose
  default comes from `skill-env.sh`, and being unattended is not a reason to spend a fleet the user
  declined. The one exception is a forge reviewer that declined the change as too large to
  read: `autopilot` Step 6 replaces it with one `review-code --scale 2` swarm on the user's
  standing instruction, unless `--review false` was set explicitly. A `--branch default` run pushes the default branch and ends — Steps 5–10 have
  no change request to drive — which is safe to honour because `fix-freeform`'s own Step 2b
  has already forced a feature branch for Terraform, a protected default branch, or a dirty
  tree.
- **It supersedes `fix-linear`/`fix-freeform` Important Rule 1** (never push, never open a
  merge request) for the one branch it created, and for nothing else. That carve-out is
  written into `autopilot` explicitly; it is not something an agent may infer.
- **It may ask, but asking is the exception.** Remote Control makes a mid-run
  `AskUserQuestion` answerable from a phone, so the calls that are expensive to get wrong
  — anything irreversible or chargeable, a product decision a thread needs — get asked
  rather than guessed, and an escalation the run could act on immediately no longer has to
  end it. Everything else still gets the most defensible option and a ledger line, because
  a question stalls the run until somebody answers it.

**`autopilot` Step 9's base check skips its agent only on evidence.**

- **An empty intersection does not earn the skip.** Two branches editing different files is the table row the whole step exists for. The symbol grep answers it, so the grep finding nothing is its own condition.
- **The suite must be green on the merged tree.** Checkers pin prose here, `CLAUDE.md` included, so a prose-only overlap is evidence only once the suite has run. A suite that cannot run is not green, and that one credential failure does not fire the re-auth gate, because it only earns a skip.

`fix-feedback --autonomous` is the only sanctioned relaxation of that skill's "never write
unasked" rule. It still never pushes — committing and pushing belong to the caller — and it
still never resolves a thread it disagreed with.

## Rules a skill must keep

- **Never commit with `-c commit.gpgsign=false` or `--no-gpg-sign`.** Commit with the configured signing. A signing failure goes to **The re-auth gate**, because committing unsigned is the move that gate exists against. Every skill that reaches a commit carries the rule in its commit step, and `tests/check-commit-signing-rule.py` pins it.
- **A skill body never contains a `$` followed by a digit.** The harness substitutes the argument words into the skill text at invocation, zero-indexed, so a positional field in an `awk` program arrives rewritten while the file on disk still looks correct. Sweep for `$0` too.
- **A skill's name is never a built-in's.** A built-in wins the name and the skill never fires, which is why the resume skill is `/unpause`.
- **A body reaches a helper on stdin, by a quoted heredoc or a redirect from a file, never as an argument.** The worktree guard reads the command's text, heredoc included, and refuses a heredoc naming `git` that feeds a script outside the worktree, so each posting path shows both forms. `tests/check-stdin-body-rule.py` pins it per posting path.
- **A swarm agent names its model and never an effort.** A missing model inherits `CLAUDE_CODE_SUBAGENT_MODEL`, and a per-stage effort pin is paid once per agent across a whole run. The one effort pin is the fix skills' single implementer, at `xhigh`. `tests/check-swarm-verify-loop.py` pins both.
- **A fix list applied on a cheaper model is re-checked, at most twice.** `changes-description` and `docs-humanize` re-check their Sonnet fix pass on Opus against the list it was given, allow one more pass, and return what is still open in `recheck.outstanding`. Never report a correction the re-check did not clear.
- **`review-code` verifies one panel per file, at most six locations each.** The agent count is the cost. A claim no ballot names is unverified, never refuted.
- **An agent that calls the advisor restates it.** Every swarm prompt and every implementer prompt carries the `Advisor said:` rule: a `Bash` call with the command `true` whose `description` restates the advice. Only the calling agent can read the reply, and `tools/agent-watch/` looks for the restatement in that agent's own transcript. A session relays a subagent's advice in the same form, because a long relay written as text is summarized.
- **A message goes to the agent ID, never to a name.** In some sessions the `Agent` tool has no `name` field, and a name can move to a newer agent. A fix run keeps the ID in `run.implementer` of the items file, which the published page leaves blank, and spawns a fresh agent only when there is no ID or a send returns `"success":false`. `tests/check-swarm-verify-loop.py` pins it. Before you change it, read [Why a message goes to the agent ID](../../../../docs/rationale/fix-skills.md#why-a-message-goes-to-the-agent-id).
- **An agent stops only a process it started, by the ID it got at the start.** Several runs share one machine, so `pkill`, `killall` or an ID found by name or pattern stops theirs too. The implementer and executor briefs of both fix skills, the `fix-feedback` brief and `review-code`'s prompts carry the rule, and `tests/check-swarm-verify-loop.py` pins it.
- **A ping that needs the user names `question`, `blocked` or `failed`.** At the `warn` threshold `notify.py` does not send a `stop` or `progress` ping, and a ping with no level word is a `stop`. A skill passes the run's ping threshold as `--info` or `--warn` on the run's first ping and when the run's threshold changes, never on its other pings. A run's closing ping names `done` (merged, pushed, or committed under `--autopilot false`) or `ready` (held unmerged under `--merge false`), and both send at either threshold. A quota pause that arms its own return names `paused`, which sends at either threshold too. Under `--ping off`, or `false`, a run sends no ping at all: the fix skill's Step 0 runs `notify.py --silence` before the checklist publish, every caller skips the `ping` skill and ticks its item `skipped`, and no skill ever passes `off` to the `ping` skill, whose Step 0 reads it as a disarm. `tests/check-ping-threshold.py` pins the fix skills' first ping, every closing ping, the pause ping and every `--ping off` caller.

## Adding a New Skill

1. Create a new directory: `<skill-name>/`
2. Add a `SKILL.md` file with a `name` and a `description` in its frontmatter, then the skill's prompt and behavior
3. If the skill needs helper scripts, add them to `../scripts/`
4. Run `./install.sh` from the repo root to symlink it

**If the skill writes or edits code, restate the no-comments rule in the file that its agents read.**
`~/.claude/CLAUDE.md` (from `.claude/CLAUDE.md` in this repo) forbids agent-written code
comments in every repository, but a skill's subagents receive only the skill's own prompt
— they never see the user's `CLAUDE.md`. A skill that leaves the rule implicit will have
its subagents comment freely. Copy the wording from `fix-linear/build.md`.

## Before changing a mechanism, read its history

The reasoning and the incidents behind the rules here are in [agents-skills-1.md](../../../../docs/rationale/agents-skills-1.md) and [agents-skills-2.md](../../../../docs/rationale/agents-skills-2.md), one copy for every profile. Each line names the rule as `skills.md`, `runs.md` or `reviews.md` in [profiles/.claude/rules/](../../../.claude/rules/) does.

- **A skill must never hardcode what differs between machines**: before changing a value that differs between machines in a skill, or `skill-env.sh`, read [A skill must never hardcode what differs between machines](../../../../docs/rationale/agents-skills-1.md#a-skill-must-never-hardcode-what-differs-between-machines).
- **A forge helper's subcommand list is derived from its own source**: before changing a forge helper's `help` output or its subcommand list, read [A forge helper's own source is the only honest list of what it can do, and the usage line must be generated from it](../../../../docs/rationale/agents-skills-1.md#a-forge-helpers-own-source-is-the-only-honest-list-of-what-it-can-do-and-the-usage-line-must-be-generated-from-it).
- **A clip has to announce itself**: before changing what a forge helper returns, or how `job-log` clips, read [Projection and bounding belong at the helper boundary, and a clip has to announce itself](../../../../docs/rationale/agents-skills-1.md#projection-and-bounding-belong-at-the-helper-boundary-and-a-clip-has-to-announce-itself).
- **An empty diagram is worse than no diagram**: before changing `changes-diagram`'s mode choice or its fallback, read [An empty diagram is worse than no diagram](../../../../docs/rationale/agents-skills-1.md#an-empty-diagram-is-worse-than-no-diagram).
- **The diagram is drawn before the merge, because the merge destroys what it reads**: before changing where `autopilot` draws the diagram, or the post-merge recipe, read [The diagram is drawn before the merge, because the merge destroys what it reads](../../../../docs/rationale/agents-skills-1.md#the-diagram-is-drawn-before-the-merge-because-the-merge-destroys-what-it-reads).
- **The diagram's publish target is configuration**: before changing `changes-diagram`'s publish target or its external resources, read [The diagram's HTML is the artifact, and the publish target is configuration](../../../../docs/rationale/agents-skills-1.md#the-diagrams-html-is-the-artifact-and-the-publish-target-is-configuration).
- **The diagram page's first reader is a phone, and the page must say so**: before changing the diagram template's viewport, zoom or pinch handling, read [The diagram page is read on a phone, and nothing about that was true](../../../../docs/rationale/agents-skills-1.md#the-diagram-page-is-read-on-a-phone-and-nothing-about-that-was-true).
- **One script reaches the self-hosted artifact store**: before changing `publish-artifact.sh` or its five keys, read [The self-hosted store is reached through one script, and five keys carry what differs](../../../../docs/rationale/agents-skills-1.md#the-self-hosted-store-is-reached-through-one-script-and-five-keys-carry-what-differs).
- **A run's obligations live on a published page, not in its context window**: before changing `run-checklist.py` or how a run seeds its checklist, read [A run's obligations live on a page it reads, not in its context window](../../../../docs/rationale/agents-skills-1.md#a-runs-obligations-live-on-a-page-it-reads-not-in-its-context-window).
- **The plan gate holds until a plan exists or the user waives it**: before changing the plan gate or the `plan` tick guard in `run-checklist.py`, read [The plan gate was waivable because nothing observed a run that skipped it](../../../../docs/rationale/agents-skills-1.md#the-plan-gate-was-waivable-because-nothing-observed-a-run-that-skipped-it).
- **Merges serialize on git refs, never a forge label**: before changing `merge-claim.sh` or `autopilot` Step 9's queue, read [The merge claim was an eventually-consistent label, and five tickets were one wrong primitive](../../../../docs/rationale/agents-skills-1.md#the-merge-claim-was-an-eventually-consistent-label-and-five-tickets-were-one-wrong-primitive).
- **The merge queue is a page, and every write is a whole snapshot**: before changing `merge-queue/queue.py`, the README marker it resolves or `watch.sh --queue`, read [The claim order was in git refs, where only the run holding the mutex could read it](../../../../docs/rationale/agents-skills-2.md#the-claim-order-was-in-git-refs-where-only-the-run-holding-the-mutex-could-read-it).
- **Every gating `template` flag has a caller**: before changing a `run-checklist.py template` flag or the `--iac` re-seed, read [A template flag with no caller is a seeded item nothing can ever seed](../../../../docs/rationale/agents-skills-1.md#a-template-flag-with-no-caller-is-a-seeded-item-nothing-can-ever-seed).
- **A base-check finding was routed before the push that could anchor it**: before changing the order of the base merge, the push and the routing in `autopilot` Step 9, read [A base-check finding is routed before its push, so it cannot anchor](../../../../docs/rationale/agents-skills-1.md#a-base-check-finding-is-routed-before-its-push-so-it-cannot-anchor).
- **The base check skips its agent only on a proven prose-only overlap**: before changing when `autopilot` Step 9 skips the base-check agent, read [The base check's agent was unconditional, so a prose-only overlap and a queue re-entry each paid for one](../../../../docs/rationale/agents-skills-1.md#the-base-checks-agent-was-unconditional-so-a-prose-only-overlap-and-a-queue-re-entry-each-paid-for-one).
- **A page the user is told to refresh must be worth refreshing**: before changing the run checklist's refresh control or item links, read [The checklist page is read by refreshing it, so refreshing had to stop being a punishment](../../../../docs/rationale/agents-skills-1.md#the-checklist-page-is-read-by-refreshing-it-so-refreshing-had-to-stop-being-a-punishment).
- **A self-contained page does not own the chrome around it**: before changing a published page's icon or `publish-artifact.sh`'s icon injection, read [A self-contained page does not own the chrome around it](../../../../docs/rationale/agents-skills-1.md#a-self-contained-page-does-not-own-the-chrome-around-it).
- **Every published page is rendered by a script from one design system**: before changing `pagekit.py`, `render-plan.py`'s schema, or how any page is stamped, styled or ordered, read [Every published page is rendered by a script from one design system](../../../../docs/rationale/agents-skills-1.md#every-published-page-is-rendered-by-a-script-from-one-design-system).
- **A stack's order was recorded where nothing could read it**: before changing `--stack` stages or `reconcile --stage`, read [A stack's order was recorded where nothing could read it](../../../../docs/rationale/agents-skills-1.md#a-stacks-order-was-recorded-where-nothing-could-read-it).
- **A cross-repo sequence lived in the agent's context**: before changing a stage's `slug`/`path`, `after` ordering or `run-checklist.py add`, read [A sequence across several repositories lived in the agent's context](../../../../docs/rationale/agents-skills-1.md#a-sequence-across-several-repositories-lived-in-the-agents-context).
- **Never yielding is the silent half of never blocking**: before changing when a run ends its turn, read [Never yielding is the silent half of never blocking](../../../../docs/rationale/agents-skills-1.md#never-yielding-is-the-silent-half-of-never-blocking).
- **A dead credential is a question, and the skills were instructing the opposite**: before changing The re-auth gate, read [A dead credential is a question, and the skills were instructing the opposite](../../../../docs/rationale/agents-skills-1.md#a-dead-credential-is-a-question-and-the-skills-were-instructing-the-opposite).
- **A run turned commit signing off on its own initiative, and nothing anywhere told it not to**: before changing the commit step of any skill that commits, read [A run disabled commit signing on its own initiative, and no skill said not to](../../../../docs/rationale/agents-skills-1.md#a-run-disabled-commit-signing-on-its-own-initiative-and-no-skill-said-not-to).
- **A rewrite needs a substrate**: before changing `docs-humanize`'s fact ledger, read [A rewrite needs a substrate](../../../../docs/rationale/agents-skills-1.md#a-rewrite-needs-a-substrate).
- **An autonomous run waits with `Monitor`, never with sleep**: before changing how a run waits on a pipeline or a review, read [An autonomous run waits with `Monitor`, never with sleep](../../../../docs/rationale/agents-skills-1.md#an-autonomous-run-waits-with-monitor-never-with-sleep).
- **A failed poll emits, and a smoke test proves the watcher**: before changing `watch.sh`'s poll-failure handling or the adapters' output shape, read [A watcher that cannot see must say so, and a smoke test is the only thing that proves it can](../../../../docs/rationale/agents-skills-1.md#a-watcher-that-cannot-see-must-say-so-and-a-smoke-test-is-the-only-thing-that-proves-it-can).
- **Green is not an end state, and an in-flight item nothing validates is not an armed run**: before changing `watch.sh`'s all-green line or the `Stop` hold on a finished workflow, read [Green is not an end state, and an in-flight item nothing validates is not an armed run](../../../../docs/rationale/agents-skills-1.md#green-is-not-an-end-state-and-an-in-flight-item-nothing-validates-is-not-an-armed-run).
- **Arm the Step 5 watcher from outside every repository**: before changing the directory `autopilot` arms its Step 5 watcher from, read [The watcher-cwd rule forbade the only state available, and the route it ruled out works](../../../../docs/rationale/agents-skills-1.md#the-watcher-cwd-rule-forbade-the-only-state-available-and-the-route-it-ruled-out-works).
- **Reviews outrank CI**: before changing the order `autopilot` works threads, CI and the apply, read [Reviews outrank CI, and the gates that stay are the point](../../../../docs/rationale/agents-skills-1.md#reviews-outrank-ci-and-the-gates-that-stay-are-the-point).
- **A blocking review verdict is a problem to clear, not a reason to stop**: before changing how `autopilot` clears a blocking review verdict, read [A blocking verdict is cleared, not escalated, and a button press is not a hand-off](../../../../docs/rationale/agents-skills-1.md#a-blocking-verdict-is-cleared-not-escalated-and-a-button-press-is-not-a-hand-off).
- **`review_decision` lives in the status call, never the thread list**: before changing where a run reads the review decision, read [The blocking verdict is not in the thread list, and the thread list looks fine without it](../../../../docs/rationale/agents-skills-1.md#the-blocking-verdict-is-not-in-the-thread-list-and-the-thread-list-looks-fine-without-it).
- **A review's `commit_sha` is not the commit the verdict was given on**: before changing how a run decides a verdict applies to the head, read [A review's commit is not the commit it was given on, and the check conclusion is what answers that](../../../../docs/rationale/agents-skills-1.md#a-reviews-commit-is-not-the-commit-it-was-given-on-and-the-check-conclusion-is-what-answers-that).
- **A reviewer that could not see the change is replaced, never re-run**: before changing how `autopilot` handles a review its reviewer declined for size, read [Step 6: the oversize skip](../../../../docs/rationale/autopilot.md#step-6-the-oversize-skip).
- **Two reviews, and the swarm is the one with a filter**: before changing `review-code`'s skeptic stage, read [Two reviews, and the swarm is the one with a filter](../../../../docs/rationale/agents-skills-1.md#two-reviews-and-the-swarm-is-the-one-with-a-filter).
- **One defect, several lenses, one panel — the collapse runs before the verify for a reason**: before changing `review-code`'s collapse step, read [One defect, several lenses, one panel — the collapse runs before the verify for a reason](../../../../docs/rationale/agents-skills-1.md#one-defect-several-lenses-one-panel--the-collapse-runs-before-the-verify-for-a-reason).
- **Agent count is the swarm's cost, and a fix list is re-checked**: before changing a swarm's verify stage, a fix pass, or the implementer's tiering, read [Agent count is the swarm's cost, and a fix list is re-checked](../../../../docs/rationale/swarm-skills.md#agent-count-is-the-swarms-cost-and-a-fix-list-is-re-checked).
- **A review is whole, or it does not count**: before changing the scale floor, the payload `run-codex.js` builds, the whole-diff check in `workflow.js` or what `complete: false` does, read [A review is whole, or it does not count](../../../../docs/rationale/swarm-skills.md#a-review-is-whole-or-it-does-not-count).
- **A review runs on the provider asked for, or it fails loudly**: before changing `run-codex.js`, `review_provider` or how a failed Codex review is handled, read [A review runs on the provider asked for, or it fails loudly](../../../../docs/rationale/swarm-skills.md#a-review-runs-on-the-provider-asked-for-or-it-fails-loudly).
- **An agent told to review read-only still writes, and the prompt has to name the tree**: before changing `review-code`'s agent prompts, read [An agent told to review read-only still writes, and the prompt has to name the tree](../../../../docs/rationale/agents-skills-1.md#an-agent-told-to-review-read-only-still-writes-and-the-prompt-has-to-name-the-tree).
- **The two sibling swarms carried the same defect, and only one of them could name a tree**: before changing the agent prompts in `changes-description` or `review-kludge`, read [The two sibling swarms carried the same defect, and only one of them could name a tree](../../../../docs/rationale/agents-skills-1.md#the-two-sibling-swarms-carried-the-same-defect-and-only-one-of-them-could-name-a-tree).
- **Autopilot is on by default**: before changing the fix skills' hand-over to `autopilot`, read [Autopilot is on by default, and the whole design follows from one number](../../../../docs/rationale/agents-skills-2.md#autopilot-is-on-by-default-and-the-whole-design-follows-from-one-number).
- **`/autopilot <flags>` mid-run is an amendment**: before changing how `/autopilot` handles an amendment, read [`/autopilot <flags>` mid-run is an amendment, and the rule that matters is what it does *not* touch](../../../../docs/rationale/agents-skills-2.md#autopilot-flags-mid-run-is-an-amendment-and-the-rule-that-matters-is-what-it-does-not-touch).
- **One flag surface across both fix skills**: before changing a fix-skill flag or its `skill-env.sh` default, read [One flag surface across both fix skills, differing by machine and not by skill](../../../../docs/rationale/agents-skills-2.md#one-flag-surface-across-both-fix-skills-differing-by-machine-and-not-by-skill).
- **The question round is written once, and the requirements leave with the description**: before changing `spec/questions.md`, the fix skills' `--spec` flag, `/spec` or `render-plan.py --requirements`, read [The question round is written once, and the requirements leave with the description](../../../../docs/rationale/agents-skills-2.md#the-question-round-is-written-once-and-the-requirements-leave-with-the-description).
- **The ticket above a task is its project or initiative, never another ticket**: before changing `plan-tasks`, its labels, or how `fix-linear` reads a ticket's repository, subtasks, blockers and initiative, or when `autopilot` closes a parent, read [The ticket above a task is its project or initiative, never another ticket](../../../../docs/rationale/agents-skills-2.md#the-ticket-above-a-task-is-its-project-or-initiative-never-another-ticket).
- **A brief comes before the spec, and is its input**: before changing `refine-brief`, its templates, or how `spec` treats an existing document, read [A brief comes before the spec, and is its input](../../../../docs/rationale/agents-skills-2.md#a-brief-comes-before-the-spec-and-is-its-input).
- **A human step lives on the ticket, and the landing reads it there**: before changing the `## Human steps` section, the `needs human` label, `fix-linear` Step 1e or the hold in `autopilot`, read [A human step lives on the ticket, and the landing reads it there](../../../../docs/rationale/agents-skills-2.md#a-human-step-lives-on-the-ticket-and-the-landing-reads-it-there).
- **A plan approved in advance is still a plan**: before changing the fix skills' `--approve-plan` flag, its approval command or its `autopilot` checkpoint row, read [A plan approved in advance is still a plan, and never a waiver](../../../../docs/rationale/agents-skills-2.md#a-plan-approved-in-advance-is-still-a-plan-and-never-a-waiver).
- **`--quick-description` is about latency, not agent count**: before changing `--quick-description`, read [`--quick-description` is about latency, not about agent count](../../../../docs/rationale/agents-skills-2.md#--quick-description-is-about-latency-not-about-agent-count).
- **A resolved flag is a promise with no assertion behind it**: before changing `autopilot` Step 4's flag checkpoint, read [A resolved flag is a promise, and nothing between Step 0 and the push was checking it](../../../../docs/rationale/agents-skills-2.md#a-resolved-flag-is-a-promise-and-nothing-between-step-0-and-the-push-was-checking-it).
- **Several correctly-sized swarms are not correctly sized**: before changing `autopilot` Rule 18 or swarm scheduling, read [Several correctly-sized swarms running together are not correctly sized](../../../../docs/rationale/agents-skills-2.md#several-correctly-sized-swarms-running-together-are-not-correctly-sized).
- **A decision record that lands after the merge has been delivered to nobody**: before changing `autopilot`'s decision-record fold, read [The decision record is captured as the calls are made and published while the change request is still open](../../../../docs/rationale/agents-skills-2.md#the-decision-record-is-captured-as-the-calls-are-made-and-published-while-the-change-request-is-still-open).
- **"Merged" is not "deployed"**: before changing `autopilot`'s deploy verification, read ["Merged" is not "deployed", and the gap is where an unattended run lies without meaning to](../../../../docs/rationale/agents-skills-2.md#merged-is-not-deployed-and-the-gap-is-where-an-unattended-run-lies-without-meaning-to).
- **A field that is printed and never read is worse than one that was never fetched**: before changing `fix-linear` Step 1d, read [A field that is printed and never read is worse than one that was never fetched](../../../../docs/rationale/agents-skills-2.md#a-field-that-is-printed-and-never-read-is-worse-than-one-that-was-never-fetched).
- **A change request covering several tickets linked only the one in its title**: before changing how `fix-linear` links several tickets, read [A change request covering several tickets linked only the one in its title](../../../../docs/rationale/agents-skills-2.md#a-change-request-covering-several-tickets-linked-only-the-one-in-its-title).
- **The phone is armed at the start of the run, not at the hand-off 96% of the way through it**: before changing where the fix skills arm the ping or pass the run's threshold, read [The phone is armed at the start of the run, by whichever skill the run starts in](../../../../docs/rationale/agents-skills-2.md#the-phone-is-armed-at-the-start-of-the-run-by-whichever-skill-the-run-starts-in).
- **A change request's link is pushed the moment it exists, never left to a turn-end summary**: before changing `autopilot` Step 4b's link ping or what `warn` does to it, read [The merge request's link is pushed when it is created, not when a turn mentions it](../../../../docs/rationale/agents-skills-2.md#the-merge-requests-link-is-pushed-when-it-is-created-not-when-a-turn-mentions-it).
- **The run's first ping carries its threshold**: before changing the fix skills' `--ping` flag or what `warn` drops from a run, read [The run's first ping carries its threshold, so warn costs nothing a run needs](../../../../docs/rationale/agents-skills-2.md#the-runs-first-ping-carries-its-threshold-so-warn-costs-nothing-a-run-needs).
- **A pause is only graceful if it was affordable**: before changing `pause`'s state file or its write order, read [A pause is only graceful if it was affordable, which inverts where the work happens](../../../../docs/rationale/agents-skills-2.md#a-pause-is-only-graceful-if-it-was-affordable-which-inverts-where-the-work-happens).
- **Stopping a run means stopping it**: before changing how `pause` stops watchers and swarms, read [Stopping a run means stopping it, not noting what was running](../../../../docs/rationale/agents-skills-2.md#stopping-a-run-means-stopping-it-not-noting-what-was-running).
- **The resume trigger is a detached poll on wall-clock**: before changing `pause`'s resume trigger, read [The resume trigger is a detached background poll on wall-clock, and all three of those words were wrong at first](../../../../docs/rationale/agents-skills-2.md#the-resume-trigger-is-a-detached-background-poll-on-wall-clock-and-all-three-of-those-words-were-wrong-at-first).
- **Quota comes from `quota.py` for every provider the run uses, and a window meter's `group` gates the pause**: before changing how a skill reads quota, or `quota.py`, read [One script reads the quota of both providers](../../../../docs/rationale/agents-skills-2.md#one-script-reads-the-quota-of-both-providers) and [Quota is read from the `claude-usage` cache and never from the API](../../../../docs/rationale/agents-skills-2.md#quota-is-read-from-the-claude-usage-cache-and-never-from-the-api).
- **A swarm's resume cache is keyed on the diff**: before changing how `pause` records a swarm's run ids, read [A swarm's resume cache is keyed on the diff, and the chain of run ids is cumulative](../../../../docs/rationale/agents-skills-2.md#a-swarms-resume-cache-is-keyed-on-the-diff-and-the-chain-of-run-ids-is-cumulative).
- **A *snapshot* `scriptPath` is the trap, not `scriptPath` itself**: before changing how a skill launches or resumes a `workflow.js`, read [A *snapshot* `scriptPath` is the trap, not `scriptPath` itself, and `workflow-resume` is still the one place allowed near `resumeFromRunId`](../../../../docs/rationale/agents-skills-2.md#a-snapshot-scriptpath-is-the-trap-not-scriptpath-itself-and-workflow-resume-is-still-the-one-place-allowed-near-resumefromrunid).
- **Recorded authority survives a pause; recorded evidence does not**: before changing what `unpause` re-reads, read [Recorded authority survives a pause; recorded evidence does not](../../../../docs/rationale/agents-skills-2.md#recorded-authority-survives-a-pause-recorded-evidence-does-not).
- **Run state belongs outside the repository**: before changing where run state is written, read [Run state belongs outside the repository, and the old path proved why](../../../../docs/rationale/agents-skills-2.md#run-state-belongs-outside-the-repository-and-the-old-path-proved-why).
- **A resumed run must enter its worktree first**: before changing `unpause`'s first step, read [A resumed run must enter its worktree before anything else](../../../../docs/rationale/agents-skills-2.md#a-resumed-run-must-enter-its-worktree-before-anything-else).
- **Deleting the merged branch is part of merging**: before changing `autopilot`'s branch delete after a merge, read [Deleting the merged branch is part of merging, because it is the signal something else waits on](../../../../docs/rationale/agents-skills-2.md#deleting-the-merged-branch-is-part-of-merging-because-it-is-the-signal-something-else-waits-on).
- **Review findings are persisted, not just chatted**: before changing `fix-feedback` Step 3b, read [Review findings are persisted, not just chatted](../../../../docs/rationale/agents-skills-2.md#review-findings-are-persisted-not-just-chatted).
- **The argument picks where threads are *fetched* from, never which findings are *seen**: before changing how `fix-feedback` builds its queue, read [The argument picks where threads are fetched from, never which findings are seen](../../../../docs/rationale/agents-skills-2.md#the-argument-picks-where-threads-are-fetched-from-never-which-findings-are-seen).
- **A published link is appended bare**: before changing how a skill appends a published link, read [A published link is appended bare](../../../../docs/rationale/agents-skills-2.md#a-published-link-is-appended-bare).
- **`/resume` is a built-in, so the skill is `/unpause`**: before changing a skill's name, read [`/resume` is a built-in, so the skill is `/unpause`](../../../../docs/rationale/agents-skills-2.md#resume-is-a-built-in-so-the-skill-is-unpause).
- **A `$<digit>` anywhere in a skill body is rewritten at invocation**: before changing a skill body that carries an `awk` program, read [A `$<digit>` anywhere in a skill body is rewritten at invocation, so a skill may never contain one](../../../../docs/rationale/agents-skills-2.md#a-digit-anywhere-in-a-skill-body-is-rewritten-at-invocation-so-a-skill-may-never-contain-one).
- **`acceptEdits` makes an unattended run unattendable**: before changing `permissions.defaultMode` or the post-plan mode, read [`acceptEdits` is the mode that makes an unattended run unattendable, and the destination after a plan is not a setting](../../../../docs/rationale/agents-skills-2.md#acceptedits-is-the-mode-that-makes-an-unattended-run-unattendable-and-the-destination-after-a-plan-is-not-a-setting).
- **Plan mode is not what gates `Bash`**: before changing a `Bash` permission rule, read [Plan mode is not what gates `Bash`, and a compound command is judged segment by segment](../../../../docs/rationale/agents-skills-2.md#plan-mode-is-not-what-gates-bash-and-a-compound-command-is-judged-segment-by-segment).
- **A posted body travels on stdin**: before changing how a skill posts a body through a helper, read [The isolation guard reads a command's text, so a mandated heredoc is a step with no runnable form](../../../../docs/rationale/agents-skills-2.md#the-isolation-guard-reads-a-commands-text-so-a-mandated-heredoc-is-a-step-with-no-runnable-form).
- **Verify an installer change outside the worktree**: before changing how a fix skill verifies an installer change, read [The guard refuses a scratch `HOME`, so the step prescribing one had no runnable form](../../../../docs/rationale/agents-skills-2.md#the-guard-refuses-a-scratch-home-so-the-step-prescribing-one-had-no-runnable-form).
- **A redirect operand from a worktree is a literal path**: before changing a redirect in a step that runs from a worktree, read [A variable in a redirect operand is refused, and the catalogue had stopped being read as an enumeration](../../../../docs/rationale/agents-skills-2.md#a-variable-in-a-redirect-operand-is-refused-and-the-catalogue-had-stopped-being-read-as-an-enumeration).
- **One `git` capture per fence in `review-code`**: before changing `review-code` Step 0 or Step 1, read [The step that resolves the mode ran before the mode was known, so its refused command was on every path](../../../../docs/rationale/agents-skills-2.md#the-step-that-resolves-the-mode-ran-before-the-mode-was-known-so-its-refused-command-was-on-every-path).
- **Incoming mode was never unrunnable — its review worktree was in the wrong place**: before changing where `review-code` Incoming mode puts its worktree, read [Incoming mode was never unrunnable — its review worktree was in the wrong place](../../../../docs/rationale/agents-skills-2.md#incoming-mode-was-never-unrunnable--its-review-worktree-was-in-the-wrong-place).
- **`review-kludge` Step 1 computes no default branch**: before changing `review-kludge` Step 1, read [The sibling block was refused too, and the value it computed was dead](../../../../docs/rationale/agents-skills-2.md#the-sibling-block-was-refused-too-and-the-value-it-computed-was-dead).
- **`review-kludge` Stage 2 returns references**: before changing `review-kludge` Stage 2, read [A stage that re-emits its whole input has a ceiling, and crossing it looked like a clean codebase](../../../../docs/rationale/agents-skills-2.md#a-stage-that-re-emits-its-whole-input-has-a-ceiling-and-crossing-it-looked-like-a-clean-codebase).
