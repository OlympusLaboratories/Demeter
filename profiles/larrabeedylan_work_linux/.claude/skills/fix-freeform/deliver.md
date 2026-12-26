## Step 5: Commit Message, Description, and the Hand-off

Immediately after implementation is complete — do not wait for the user to commit or ask for these.

On `--branch new` the description fills the merge request that 5f is about to open. On `--branch default` **there is no merge request**, so it is a change summary for the commit body, the user and the closing report. Write it as carefully either way.

### 5a. Commit message

Register the run's paths as below first, then invoke the `commit-msg` skill using the `Skill` tool, because it reads the index. On an autopilot run Step 2 in `~/.claude/skills/autopilot/commit.md` makes the commit; commit here only on `--autopilot false` or when the user asks.

**Register by name, then refresh immediately before the commit.** `git add -A` and `git add .` are forbidden, and so are `git add -u`, `git commit -a`, their long forms, and `git add -- .`, which is the same sweep. Register the paths this run changed, and nothing else, as soon as the implementer reports them:

```bash
git add -- <every path this run changed>
```

**The index is the run's record of its paths, and the content it holds goes stale.** Register a path changed after that right after the edit, never before it: `git add` on a path still equal to `HEAD` records nothing. Take the paths from the implementer's report and your own edits, never from `git status`, which names an agent's stray file too. Then refresh every registered path immediately before the commit, from the repository root:

```bash
git update-index --remove --again
```

It re-stages each registered path's current content, drops a registered file deleted since, and touches nothing else. **The flag order is load-bearing**: `--again --remove` refreshes nothing and exits `0`, and so does the right order run from a subdirectory, because it refreshes only the paths under the working directory. It needs an index equal to `HEAD` when the run starts editing. An empty index here means nothing registered the run's paths, so register them now from the same two sources.

**The forbidden shapes fail in opposite directions, so never swap one for another.** `git add -A` and `git add .` commit whatever is sitting in the tree, an agent's stray file included. `git add -u` and `git commit -a` **silently drop a new file the run created**. The explicit list stages exactly the run's own paths. **It bounds paths and not content**: a stray line in a file this run also changed is staged with it.

**When this skill made the commit, then read the tree after the commit, against the paths the commit touched.** On an autopilot hand-off it made none, so skip this read.

```bash
git status --porcelain --untracked-files=all
```

```bash
git show --name-only --format= HEAD
```

**A path in both lists, with any status but `??`, stops the run before the push.** The commit left part of its content behind. Read `git diff -- <path>` first. When the change is this run's own, register it, then ask whether the commit is already on a remote:

```bash
git add -- <path>
```

```bash
git branch -r --contains HEAD
```

No output means the commit is on no remote, so amend it with `git commit --amend --no-edit`. Any output means the commit is pushed, and a pushed commit is never amended: make a follow-up commit with `git commit -m "<follow-up message>"` instead, with a message from `commit-msg`. The signing rule below applies to both. Then read the tree again. When you cannot attribute the change to this run, leave it out of the commit and ask: `AskUserQuestion` naming the path and its diff, with a `question` ping.

**Every other path it names is reported, and none is a thing to stage.** Report a tracked path outside this commit on a line of its own, and leave the user's own uncommitted work exactly where it is. Anything else is a path this run did not create: report it, with its contents when it is small, and never fold it into a commit. The read has three blind spots. A path an ignore rule hides is invisible to it, and to every staging command too. A stray write inside a path this run changed is staged with that path and not reported, so read the diff of what you staged when an agent has touched the tree. And a forgotten registration reads exactly like a stray.

**Commit under the repository's own configuration, and never disable signing.** `git -c commit.gpgsign=false commit …` is forbidden, and so is `--no-gpg-sign`, overriding `gpg.format`, writing the repository's own config, and every other route to the same place. A run that believes signing has to come off says so and asks, and never decides it alone.

**A signing failure is a credential problem, so it goes to The re-auth gate and never to a switch.** Name the key that failed and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask. Never commit unsigned instead.

**`error: cannot run gpg: No such file or directory` is a red herring.** Under `gpg.format=ssh` a commit is signed by `ssh-keygen`, and `gpg` makes no signature. A genuinely *unsigned* commit prints no error, just `N`. That message is git failing to **verify** a **PGP** signature, such as the forge's own on a merge commit, with no `gpg` installed. So `%G?` reading `N` beside the error means *could not verify* rather than *unsigned*. To learn whether signing works, make a commit and read `git log -1 --format='%G? %GS'`, where `G` and a signer identity mean it does.

### 5b. Change description

**Immediately** invoke the `changes-description` skill using the `Skill` tool, in the same turn as the commit message. Do NOT wait for the user to respond to the commit message first, and ignore the suggestion to run `/commit` that `commit-msg` ends with.

**The description must come from this skill.** If you are composing prose for a description field yourself, you have skipped a required step: invoke `changes-description` with `--inline` at the very least. **Only an artefact that skill produced counts**, named by its workflow run id or by the `--inline` fact-check it ran.

**`--quick-description true` → pass `--inline` and nothing else. `--quick-description false` → pass no flag at all** and let the full four-persona panel sit. `--inline` runs no workflow and writes the description in this same turn. `--one-shot` and `--quick` are unreachable from here.

**The turn only yields on `--quick-description false`.** There, `changes-description` launches a background workflow and hands the turn back before the description exists. Yield with it, and never block on it (`TaskOutput`, `Monitor`, a poll loop): the completion notification brings the description. On `--quick-description true`, continue through the rest of Step 5, up to and including the hand-off in 5f, in the same turn.

**Then append the requirements block, when this run's approved plan carries `requirements`.** Take the `<details>` block out of `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, and put it straight after the description text, unchanged.

Never hand it to `changes-description`: it stays outside the word budget and the fact-check. On `--quick-description false` it waits for the swarm's text. It goes wherever the description goes, `--autopilot false` and `--branch default` included.

### 5c. Call-flow diagram — `--diagram true`, on `--autopilot false` or `--branch default`

**On an autopilot `--branch new` run this step is autopilot's, not yours.** Otherwise invoke the `changes-diagram` skill using the `Skill` tool once the description is away. Pass the base explicitly on the `--branch default` path (`origin/<DEFAULT_BRANCH>`), since there is no feature branch for it to infer one from. If the skill is not installed on this machine, say so rather than hand-rolling a diagram.

### 5d. Re-print the commit message, verbatim

In the turn that presents the description, close by repeating the commit message from 5a, exactly as `commit-msg` produced it or as the user since corrected it, never re-worded or summarized, in its own fenced block under a `Commit message` heading.

### 5e. Review swarm — `--review true`, on `--autopilot false` or `--branch default`

**On an autopilot `--branch new` run this step is autopilot's, not yours.** Otherwise invoke the `review-code` skill using the `Skill` tool once the commit message has been re-printed.

**Run it after the description, never at the same time.** A confirmed finding usually changes the code, which makes the description stale.

**Pass the base explicitly on the `--branch default` path** — `--base <DEFAULT_BRANCH>`, the bare branch name rather than `origin/<DEFAULT_BRANCH>`, since `review-code` prepends the remote itself. On an escalated `--branch new` run pass no base. On either path, add `--provider <list>` when `--review` named one.

Invoking it is the opt-in, and `review-code` sizes its own fleet to the diff, so do not stop to confirm that one is warranted.

It launches in the background and yields the turn, with a `wf_…` run ID for each provider. Yield with it, present the findings when the completion notification arrives, and name `/fix-feedback` as the way to work through them. If the skill is not installed on this machine, say so in one line rather than hand-rolling a review. A Codex review that did not run is a review that did not happen: say that, and never run it on Claude instead. An incomplete review does not satisfy `--review` either: continue it, as `review-code` says.

**On `--branch default` the findings are about code bound for the default branch with no merge request.** Say so when you present them: a confirmed finding is a further commit on the default branch rather than a comment on a merge request.

### 5f. Hand the run to `autopilot`, unless `--autopilot false` was passed

In the same turn that the description and the re-printed commit message go out, invoke the `autopilot` skill using the `Skill` tool and pass it the resolved flag state from Step 0 — `--branch`, `--diagram`, `--review`, `--merge`, `--max-rounds`, `--ping`, `--spec`, `--approve-plan` — as **values, not as the user's original argument string**, so an amendment made mid-run is not silently rolled back to a machine default.

**The checklist crosses the hand-off as state, not as a fresh publish.** Tick the commit-message and description items, then give `autopilot` the page's url, its update hash and **the items file**, where `plan_page` lives, along with the flags. It keeps writing to that page.

**The hand-off is not a question.** Say in one line that you are handing over and what the run will do when it gets there — "Handing to autopilot: push, open the MR, work the review, merge when it is green" — then hand over.

The branch, the registered paths, the commit message and the description already exist, so autopilot starts at Step 2 in `~/.claude/skills/autopilot/commit.md` rather than re-entering this skill.

**On `--branch default` the hand-off still happens, after 5c and 5e, and it is short.** Autopilot pushes the default branch at Step 4a in `~/.claude/skills/autopilot/open.md`, records the commit, and ends with a report saying the change is live and nobody reviewed it.

## Next

The run is not over. After `autopilot`'s final report, or after the re-printed commit message on `--autopilot false`, do Step 6 in `~/.claude/skills/fix-freeform/SKILL.md`.
