---
name: review-code
description: Review a change with a swarm of reviewers whose findings a panel of skeptics then tries to refute, so only findings that survive are reported. Covers the current branch with its uncommitted work, or a branch somebody else wrote. It launches many agents, so use it only when the user asks for a swarm, an adversarial or an ultra review, runs /review-code, or a fix run's --review flag asks for it.
---

# Ultra-Review — Adversarial Review Swarm

Run a thorough, multi-agent **adversarial review** of the changes currently being proposed locally. A fleet of reviewers examines the diff from independent angles; every candidate finding is then attacked by a panel of skeptics, and only findings that survive refutation are reported. The goal is a high-signal, low-noise review that catches real defects a single pass would miss.

The history behind its rules is in Demeter's `docs/rationale/swarm-skills.md`; read it before changing a rule here.

**Parameter:** `$ARGUMENTS` — optional. Either a **base** to diff your own work against (`main`, `origin/main`, `HEAD~3`) or an **incoming branch** written by somebody else that you have been asked to review (`dylan/ENG-441`, `origin/feature-x`). Step 0 decides which, and `--base <ref>` / `--branch <ref>` force the choice. `--provider <codex|claude|codex,claude>` picks who reviews. With no argument, the skill reviews everything that differs from the repository's default branch, including uncommitted work.

In **Incoming mode** the skill fetches the branch, checks it out into its own worktree, runs the same adversarial review, and then produces a second deliverable: a pack of ready-to-paste MR comments with verified line anchors, so the review can be left on the author's MR without rewriting it by hand.

One script, `workflow.js`, holds the whole swarm. Codex runs it through `run-codex.js`, and Claude runs it through the **Workflow** tool. Codex is the usual default, so the model that wrote the code is not the one that reviews it. Invoking this skill is an explicit opt-in to multi-agent orchestration — proceed without asking for further permission, but do respect the scaling rules below so the run stays proportional to the diff.

## Step 0: Resolve What You Are Reviewing

`$ARGUMENTS` selects one of two modes and they mean opposite things — the same word is either the base you diff *against* or the branch you diff *for*. Resolve it first, and say the resolution out loud before spending a fleet on it.

| Mode | Chosen when | What gets reviewed |
|---|---|---|
| **Local** (default) | no argument, or the argument is the default branch or a non-branch commit-ish (`main`, `origin/main`, `HEAD~3`, a tag, a SHA) | your own committed + uncommitted work, diffed against that base |
| **Incoming** | the argument names a branch that is not the default branch — somebody else's change you have been asked to review | that branch as pushed, diffed against its merge-base with the default branch |

Flags override the heuristic and are the escape hatch when it guesses wrong:

- `--base <ref>` — force Local mode against `<ref>`.
- `--branch <ref>` — force Incoming mode on `<ref>`. With `--base` too, the review is Incoming, against that base.
- `--scale <1|2|3>` — force Step 2's scale up, never down. Strip it, with its value, before resolving the mode.
- `--provider <codex|claude|codex,claude>` — who reviews. Brackets and spaces are optional: `[codex]` is `codex`, and `[codex, claude]` is `codex,claude`. Strip it, with its whole value, before resolving the mode.

Without `--provider`, this machine's setting decides. A `by_host` block can change it for one repository, so read it **from inside the repository under review**. When your working directory is somewhere else, put `cd '<that repository>' &&` in front of both commands below. In Incoming mode the review worktree does not exist yet, so use the checkout you will fetch the branch in: it has the same remote.

```bash
~/.claude/scripts/skill-env.sh get review_provider
```

The answer is `codex`, `claude` or the pair `codex,claude`. Anything else, an empty answer included, stops this skill: say which values are valid.

When the provider includes `codex`, check Codex now, before gathering anything:

```bash
~/.claude/skills/review-code/run-codex.js check
```

It prints `codex is ready`, with the two models it will use, and exits 0. On any other exit, give the user its message and stop. **Never run Claude in its place**, and never drop Codex from a pair: the user would read a review by one model as a review by the other.

Resolve the default branch first, one command per call, and **write the answer down**: every
later command takes it as a literal in place of `<DEFAULT_BRANCH>`.

```bash
git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@'
```

Nothing printed means no `origin/HEAD`, so fall back. The `2>/dev/null` is what makes that test
true: without it a clone whose `origin/HEAD` was never set prints `fatal: ref
refs/remotes/origin/HEAD is not a symbolic ref`, and the exit status says nothing either way
because a pipeline takes `sed`'s.

```bash
git for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin/main refs/remotes/origin/master
```

Take the first line. Still nothing and the default branch is `main`.

Then fetch, on its own. It is cheap, and an incoming branch may not be known locally yet:

```bash
git fetch origin --prune
```

Then decide whether the argument names a branch. `NAME` below is the invocation's argument with
any flag stripped and any leading `origin/` removed. A branch name can hold a `$(…)` or a `'`, so
keep the single quotes, and write each `'` inside the name as `'\''`:

```bash
NAME='<the argument, with any flag and any leading origin/ stripped>'
IS_BRANCH=no
if [ "$NAME" != HEAD ]; then
  git show-ref --verify --quiet "refs/remotes/origin/$NAME" && IS_BRANCH=yes
  git show-ref --verify --quiet "refs/heads/$NAME" && IS_BRANCH=yes
fi
echo "IS_BRANCH=$IS_BRANCH"
```

`HEAD` is excluded because it is a commit-ish, and `origin/HEAD` because it is a pointer to the
default branch — neither is a branch to review, and `refs/remotes/origin/HEAD` exists in most
clones.

**One command per call, and the default branch written into the next one as a literal.** This step runs from inside a worktree on every `--branch new` run, and the isolation guard refused the block this replaced as *too complex to verify that it stays inside the worktree*. The `IS_BRANCH` block above runs as one call. It may not absorb the `git fetch`, which tips it over on size alone. Shell state does not survive between calls, so the default branch has to be written in.

**Incoming** when `IS_BRANCH=yes` and `NAME` is not `<DEFAULT_BRANCH>`; **Local** otherwise. A ref that `git rev-parse` resolves but that names no branch — `HEAD~3`, a tag, a SHA — is always a base and never an incoming review.

A local branch of the same name does **not** make it Local mode. You may already have their branch from a previous review, and the local copy may be stale; Incoming mode always reviews `origin/$NAME` as pushed, not whatever your checkout remembers.

If the argument resolves to nothing even after the fetch, stop and ask which branch was meant. Do not fall back to reviewing local work — that produces a confident, clean-looking review of entirely the wrong change.

**State the resolution in one line before continuing**, e.g. `Incoming review of dylan/ENG-441 (17 commits, 9 files) against its merge-base with main, by codex.` A wrong guess costs one sentence to correct now and a whole swarm to correct later.

## Step 1: Gather the Proposed Changes

In **Local mode**, determine what "the changes being proposed locally" means and collect the diff. Run these with the Bash tool, one command per call.

Step 0 already resolved the default branch, so do not re-derive it here. The base is this skill's
own argument with any flag stripped, or `<DEFAULT_BRANCH>` when there was no argument.

```bash
git merge-base HEAD 'origin/<base>'
```

A failure there means `<base>` is not a remote branch — retry it as `git merge-base HEAD '<base>'`,
and use `<base>` itself if that fails too. A base that starts with `HEAD` goes straight to the retry,
because `origin/HEAD~3` counts back from the default branch. **Write the merge-base commit down**: every command
below takes that SHA literally, in place of `<merge base>`.

The full set of proposed changes is committed-on-branch plus staged plus unstaged, against that
base, plus every untracked file. **Keep every flag of these commands**: without them, the user's git settings change what git prints, and `workflow.js` refuses it.

```bash
git --no-pager diff --stat --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <merge base> -- .
```

```bash
git --no-pager diff --name-status --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <merge base> -- .
```

```bash
git ls-files --others --exclude-standard
```

Then capture the **full unified diff** (with a few lines of context) for the workflow:

```bash
git --no-pager diff --unified=3 --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <merge base> -- .
```

Also capture the repo root of the checkout being reviewed — the workflow needs it to keep reviewers in bounds:

```bash
git rev-parse --show-toplevel
```

Store as `REPO_ROOT`.

**Handle these cases before proceeding:**
- **No changes** (no changed file and no untracked file): tell the user there's nothing to review and stop.
- **Never reuse a merge-base from earlier in the conversation** (e.g. one `/changes-branch` printed). Recompute it now. The branch may have been rebased onto a newer default branch in between. A stale merge-base then diffs in every commit `main` gained, and the file list balloons to hundreds of unrelated paths. If `--name-status` lists far more files than expected, run `git reflog -5` and `git range-diff <old-base>..<old-head> <new-base>..HEAD` to confirm a rebase before going on.
- **A big change goes in whole.** Never trim the diff, summarize it, or leave out a file or a hunk, for either provider and whatever it costs. `workflow.js` refuses a diff in which a changed file has no section, or a hunk has lines missing. A change too big for the model fails with that reason: report it, and let the user split the change.
- **Untracked files are part of the change.** `git diff` does not show them. For each one that `git ls-files` listed, add an `A` line to the file list, and the output of `git --no-pager diff --no-index --unified=3 --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short /dev/null '<path>'` to the diff. Leave out a path that ends in `/`: it is a git repository of its own, such as another worktree. `run-codex.js` does all of this itself, and names each repository it leaves out.
- **Several profile copies of one change: collapse the identical ones to a single copy, on every diff rather than only a big one.** A change under `profiles/<profile>/.claude/` lands in three profile copies, and `profiles/check-transform.py` *enforces* in CI that the work pair is byte-identical and the home copy is their transform. That is what makes the collapse lossless. Pass one copy of each repeated hunk. After the diff, add one line for each file you left out, in exactly this form, which `workflow.js` reads: `[IDENTICAL COPY: <path left out> has the same hunks as <path shown>]`. `run-codex.js` does this itself, for hunks that are byte-identical.

  **Hash the hunk content, never the whole per-file section**: every line above the first `@@` carries the path, so two copies' sections never match. **Take each section from its first `@@` to the end and hash that**, which excludes every header git emits. **A section carrying no `@@` at all — a pure rename, a mode change — is never collapsed**, since every such section would hash alike. **Only the work pair is guaranteed identical**, so hash all three and collapse whichever actually match. And **collapse `diff` only, never `files`**: the workflow parses both its scope filter and its `reviewedFiles` out of the name-status list, so leaving that list whole keeps every changed copy in scope and `discarded` at zero.
- **Diff lives outside the session's working directory** (a worktree of another repo, a sibling checkout, any `REPO_ROOT` that isn't the cwd): run every Step 1 command with `cd <that path>` and pass that path as `repoRoot`. This case has burned a real run — see the containment rules in Step 3, which you must not skip. Subagents inherit the *session's* cwd, not yours, so a reviewer told only "the file is over there" will still `Grep` the cwd, latch onto whatever unrelated code matches the diff's vocabulary, and review that instead. Nothing about the output will look wrong: agents complete cleanly, findings are specific and well-argued, and the verification panel confirms them — against the wrong file.

### Step 1b: Incoming mode — fetch, check out, and diff their branch

**Never check their branch out in the working tree you are standing in.** That rewrites the user's files and can destroy uncommitted work. It goes in its own worktree, and that worktree lives **outside the repository** — under `~/.claude/review-worktrees/<repo>/<NAME>`.

**One command per call, and every value written into the next command as a literal.** Shell state does not survive between calls here any more than it does in Step 0, and the working directory does not survive a call that changes it either. So read each value in its own call and write it in.

First the repository name, which keys the path. `--show-toplevel` answers the *worktree* you are standing in rather than the repository, so ask for the common git directory — and ask for it **absolute**, because the bare form answers a path relative to the current directory:

```bash
git rev-parse --path-format=absolute --git-common-dir
```

That prints `<repo path>/.git`, and the repository name is the last segment of `<repo path>`. **`--path-format=absolute` is load-bearing**: the bare form prints a relative `.git` from a main checkout, which derives an empty repository name.

Then the root the review worktree goes under, read absolute for the same reason:

```bash
echo "$HOME/.claude/review-worktrees"
```

`REVIEW_WT` below is `<that root>/<repo name>/<NAME>` — an **absolute** path, written out in full on every command. Two separate things need it absolute rather than a `~`. A variable holding it does not survive the call, which is why it is written out at all; and `REPO_ROOT` is this same path, which Step 3 hands to the workflow, where it is compared against the absolute paths reviewers report — see the `REPO_ROOT` paragraph below for what an unexpanded `~` costs there.

**Put every operand you substitute in single quotes, as the commands below do, and write each `'` inside a value as `'\''`.** `<NAME>` is somebody else's branch name on a remote, which is the one value in this step the user does not control. Git accepts a `'`, a `;`, a backtick and a `$(…)` in one, and `<REVIEW_WT>` ends in it. Double quotes would run the last two.

Then the base. When the invocation named a `--base`, use it in place of `<DEFAULT_BRANCH>`, and without the `origin/` when that fails:

```bash
git merge-base 'origin/<NAME>' 'origin/<DEFAULT_BRANCH>'
```

**Write that SHA down.** Every command below takes it literally in place of `<base sha>`.

Then find out whether a review worktree for this branch is already registered:

```bash
git worktree list --porcelain
```

If `<REVIEW_WT>` is listed, refresh it in place — two calls, because the `&&` pair they replace carried no value between them anyway:

```bash
git -C '<REVIEW_WT>' fetch origin '<NAME>'
```

```bash
git -C '<REVIEW_WT>' checkout --detach FETCH_HEAD
```

If it is not listed, create it:

```bash
git worktree add --detach '<REVIEW_WT>' 'origin/<NAME>'
```

`--detach` is deliberate. This is a review, not a checkout to work in: nothing can be committed onto their branch by accident, there is no collision with a local branch of the same name, and re-running after they push more commits is a fetch plus a checkout rather than a merge.

> **The out-of-repo location is the whole mechanism that makes this mode runnable from inside a worktree.** The isolation guard refuses a git call aimed at the **shared checkout**, by `git -C` or by a `cd` into another worktree of the same repository. A worktree outside the repository directory is not the shared checkout. The review worktree used to land at `<repo>/.claude/worktrees/review/<NAME>`, on the refused side of that line.

> **Never `cd` into the review worktree.** The `cd` runs, and the shell's working directory is then **reset** to the session's own worktree, so later `git` calls run against the wrong tree and report nothing. Use `git -C <REVIEW_WT>` on every call.

Then check that nothing in the worktree differs from what the author pushed, because reviewers open its files:

```bash
git -C '<REVIEW_WT>' -c status.showUntrackedFiles=all status --porcelain --untracked-files=all --ignore-submodules=none
```

If it prints anything, stop and name those files. They can be the user's notes, so never delete or move them without asking.

Then gather everything from the review worktree, against the merge-base, one call each:

```bash
git -C '<REVIEW_WT>' --no-pager diff --name-status --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <base sha> HEAD
```

```bash
git -C '<REVIEW_WT>' --no-pager diff --unified=3 --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <base sha> HEAD
```

```bash
git -C '<REVIEW_WT>' --no-pager log --no-color --oneline <base sha>..HEAD
```

The first is the file list, the second is the diff the workflow is given, and the third is orientation — what they say they did. **`REPO_ROOT` is `<REVIEW_WT>` itself, and it has to reach the workflow as that absolute path** rather than as a `~` form. `workflow.js` tells every reviewer to read and grep under `repoRoot`, and its scope filter drops any finding whose file is absolute and does not start with it — so a `~` nothing expanded discards every absolute-path finding as a stray, leaving a quiet partial review rather than an error, since the count it logs is not something this skill surfaces. The path was written down absolute before the worktree existed, which is the one value in this step that never had to be read back.

Passing it correctly matters more here than anywhere else in this skill. Incoming mode makes "the diff lives outside the session's working directory" the *normal* case rather than the exception below — subagents inherit the session's cwd, so a reviewer that is not pointed at the worktree will read your checkout, find code with familiar names, and review the wrong branch convincingly.

There is no uncommitted work to consider in this mode. You are reviewing what they pushed; do not diff working-tree state, and do not review commits that exist only in your local copy of their branch.

Pass `changeLabel` to the workflow as `incoming changes on branch <NAME>` so the reviewers are not told they are looking at local work.

**Never let domain context name symbols that exist in the cwd but not in the diff.** When you write the orientation blurb for the reviewers (what the service does, what the change is for), keep it in the diff's own vocabulary. Borrowing identifiers from a sibling branch or a design doc — a Go type, a function name, a field like `Dataset.access[]` — hands every agent a search term that resolves somewhere other than the code under review, and that is exactly how the drift above happens.

### Step 1c: Create the run directory — Codex only

`run-codex.js` writes its payload, its log and its result into a run directory. Create a new one for each review:

```bash
mkdir -p ~/.claude/review-runs && mktemp -d ~/.claude/review-runs/wf_codex-XXXXXX
```

Write the path it prints down as `<run dir>`. **The last part of it, `wf_codex-…`, is the run ID.** The Stop hook, `wfwatch` and `/workflow-resume` all find the run by that name. **The run directory has to be inside the home folder, and never in a temporary directory.** Reviewers cannot read the home folder, and any reviewer of any repository can read `/tmp`. The script refuses a run directory anywhere else.

**It reads the change from git itself, so there is no diff to hand it.** It takes the committed, uncommitted and untracked work since the merge base, or only the commits in Incoming mode, and prints the name of every file it collapsed. When the provider includes `codex`, skip the full-diff command in Step 1 and in Step 1b, because nothing reads its output.

## Step 2: Choose the Scale

`workflow.js` works the scale out from the change it is given, for both providers:

| Change | `scale` | Lenses | Verifier votes per finding |
|---|---|---|---|
| At most 150 changed lines and at most 5 files | `1` | 6 | 3 |
| At most 1000 changed lines and at most 40 files | `2` | 6 | 3 |
| Anything larger | `3` | 8 | 5 |

Changed lines are added plus removed lines, and an identical copy counts in full. Pass `scale: 1`, or `3` when the user asks for an exhaustive or comprehensive review. A `--scale` from Step 0 can raise the scale and never lower it, and so can the number you pass. The result's `scale` is the one that ran.

**Quota is never a reason for a smaller review.** Never narrow the base, split the diff or drop a provider to save it. A review the quota cannot pay for waits until the quota resets.

When the swarm's setup cost exceeds the change — a one-file, few-dozen-line diff — say so and offer to read it yourself instead. Only the user can accept that offer.

**One swarm, whatever the harness lists.** This repo ships a copy of this skill per profile, so
a session working in it is offered directory-scoped variants — `profiles/<profile>:review-code`,
with a worktree path in front of them when the session is inside a worktree — under a reminder
to run each variant whose directory the changes touch. Obeying it launches this whole panel once
per variant over one diff. Decline the variants, size one swarm here, and run it on the unscoped
skill. The user-level `CLAUDE.md` carries the mechanism and `autopilot` Rule 18 carries the
budget; neither makes the variants a scale decision.

**Two providers are one review.** `codex,claude` gives both the same scale, and the pair is one invocation of this skill. Each half spends its own provider's quota.

## Step 3: Run the Review Swarm

For `claude`, launch the Workflow as this step says. For `codex`, launch the command in Step 3a instead. For `codex,claude`, launch both in this turn, Codex first.

Call the **Workflow** tool with `scriptPath` set to this skill's `workflow.js`. The tool does not expand `~`, so resolve the absolute path first:

```bash
echo "$HOME/.claude/skills/review-code/workflow.js"
```

Pass `args` as a JSON object:

```json
{ "diff": "<the unified diff from Step 1>", "files": "<name-status list>", "defaultBranch": "<DEFAULT_BRANCH>", "repoRoot": "<REPO_ROOT>", "scale": <1|2|3>, "changeLabel": "<omit in Local mode; 'incoming changes on branch <NAME>' in Incoming mode>" }
```

**Pass `args` as a real JSON object, never as a JSON-encoded string.** If it arrives as a string, every `args.x` lookup is `undefined` and reviewers receive a prompt whose diff section reads literally `undefined`. They do not fail — they go hunting in the working directory and produce detailed, confident findings about code that has nothing to do with your change. This has happened twice. The script now hard-throws on missing `diff`/`files`/`repoRoot` rather than running blind, so the failure is immediate and obvious instead of arriving as a plausible-looking report.

`repoRoot` is required. The script uses it twice: it tells reviewers where the code actually is, and it **deterministically drops any finding whose file does not resolve under it**. That filter is a backstop, not the primary defense — the primary defense is that reviewers actually receive the diff.

It uses `repoRoot` a third time, to **canonicalise** each finding's path against the changed-file list, and that is what makes the collapse work: one lens writes `src/thing.py`, another writes the absolute path, and a key built from the raw strings puts the same defect in two different clusters. The filter's accept/reject set is unchanged — what changed is that it returns the path it matched instead of a boolean.

**After launch, confirm the reviewers got the diff before trusting any result.** Read the first agent transcript in the run's directory and check that the prompt holds real diff text, not `undefined`:

```bash
python3 - <<'PY'
import json,glob,sys
d=sorted(glob.glob('<transcriptDir>/agent-*.jsonl'))[0]
for l in open(d):
    m=(json.loads(l).get('message') or {})
    if m.get('role')!='user': continue
    c=m.get('content'); t=c if isinstance(c,str) else ' '.join(x.get('text','') for x in c if isinstance(x,dict))
    i=t.find('Unified diff')
    if i<0: continue          # the FIRST user message is a harness preamble, not the task
    print(t[i:i+300]); break
else:
    print('NO DIFF SECTION IN ANY USER MESSAGE')
PY
```

If that prints `undefined`, stop the run immediately (`TaskStop`) — every finding it produces will be about the wrong code.

The script lives in [`workflow.js`](workflow.js) beside this file and encodes the review → collapse → adversarial-verify pipeline. Its one barrier, between the review and verify stages, is deliberate: candidates collapse on `file:line` before any skeptic is spawned. Do not restructure it back into a `pipeline` over the dimensions. The verify stage runs one panel of skeptics per changed file, at most six locations each, rather than one per location: every agent pays the same fixed context before it reads a line, so the agent count is the cost, and a skeptic holding a file's findings together can see two that contradict each other.

**Never point `scriptPath` at a Workflow snapshot (`…/<session>/workflows/scripts/review-code-wf_<id>.js`), and never pass `resumeFromRunId` yourself.** A snapshot is frozen when it is taken, so replaying it discards every fix made since. The live `workflow.js` is re-read on every invocation and has no stale copy to replay. The diff still goes inline in `args` on every launch, because the resume cache is content-addressed over each agent's whole prompt: that is what voids the cache when a paused branch moves. `/workflow-resume` is the one route back into a dead run. It pairs `resumeFromRunId` with this live `workflow.js` and recovers the original `args` with `workflow-runs.py args <run_id>`.

## Step 3a: Run the Swarm on Codex

Run this as a background Bash command (`run_in_background: true`), with every value written in as a literal in single quotes, because a branch name can hold a `$(…)` that double quotes would run. Write each `'` inside a value as `'\''`: git accepts one in a branch name, and `<REPO_ROOT>` can end in that name.

```bash
~/.claude/skills/review-code/run-codex.js '<run dir>' --repo-root '<REPO_ROOT>' --default-branch '<DEFAULT_BRANCH>' --scale <1|2|3>
```

Add `--base '<base>'` only when the invocation named a base. Without it, the base is the default branch. In Incoming mode, add `--branch '<NAME>'`: it reviews only what the author pushed, and refuses a worktree that holds anything else.

**With `codex,claude`, give Claude the change that Codex read.** Once this command prints `reviewing`, read `<run dir>/files.txt` and `<run dir>/diff.txt`, and pass their whole text to the Workflow as `files` and `diff`. A diff you captured yourself can be of another moment, and the two would then review different changes. If the command ends without that line, give the user its message and stop.

It runs the same `workflow.js`, so the lenses, the collapse and the skeptic panels are the ones Claude gets. Each agent is one `codex exec` call, on the model and effort its tier maps to: `review_codex_opus` for an agent `workflow.js` puts on `opus`, and `review_codex_sonnet` for one it puts on `sonnet`. `skill-env.sh` holds both. It can read the repository, write only in its own scratch folder, and reach no network from its commands. It cannot read the rest of your home folder, except installed tools. Those commands do not get this session's environment variables, and the user's own Codex settings and rules do not apply.

On both providers, a skeptic whose ballot leaves out a claim is asked again, at most twice. A ballot still short after that leaves the review incomplete.

| Exit | Meaning |
|---|---|
| `0` | `<run dir>/result.json` holds the result. |
| `1` | Nothing was reviewed: every lens failed, or the run was stopped. |
| `2` | A wrong argument, a run directory outside the home folder, no change to review, an Incoming worktree that is not clean, a repository that changed while its diff was read, or a `resume` of a review that is still running. Nothing started. |
| `3` | Codex is missing or logged out, its sandbox does not start or does not hide files, or it does not offer a model to this login. There is no result. |
| `4` | The review is incomplete. `result.json` holds the partial result, with `"complete": false`. |
| `5` | Codex reached a usage limit, and the review stopped there. The message holds Codex's own words. |

**A review that ended early continues. It does not start again.** Run this in the background, as you ran the first one:

```bash
~/.claude/skills/review-code/run-codex.js resume '<run dir>'
```

It keeps every reviewer that finished, runs the rest, and says how many it kept. It takes no other option, because the run directory holds the first ones. When the code or its base changed since then, no answer fits any more, so every reviewer runs again and the review is still whole. For exit `3`, remove the cause first. For exit `5`, wait for the limit to reset first: `~/.claude/scripts/quota.py read codex --new` prints the time.

## Step 3b: Surface the Run ID for `wfwatch`

In the turn that launches the review, print its real run ID, verbatim, with the command that watches it. For Claude it is the `runId` in the tool result. For Codex it is the name of the run directory. For a pair, print one block for each.

```
🛰  review-code swarm launched on <provider> — run ID: wf_ab12cd34
   Watch it live in another terminal:  wfwatch wf_ab12cd34
   One-shot snapshot instead:          wfwatch wf_ab12cd34 --once
```

Agent Watch shows either one too, under this session.

Then end your turn. Do not wait, poll, sleep, `Monitor`, `TaskOutput` or `ScheduleWakeup`; answer other prompts normally. The completion notification is the only thing that resumes this skill, at Step 4.

## Step 4: Present the Report

**Collect every review you launched before reporting.** A Codex review's result is `<run dir>/result.json`: the same object the Workflow returns, plus `provider`. With two providers, the first to finish earns one line naming the one still running, then the turn ends again. One report covers both.

**A provider that failed did not review.** Say so in the report's first line, with its error message, and never let the other provider's findings stand for it. Where it was the only provider, there is no report: say that the review did not happen.

**An incomplete review is not a review.** `complete: false` in a result, from either provider, means a lens failed, a skeptic died, or a claim is short of a verdict. Say that first, and present the findings as partial. It does not satisfy `--review`, and nothing merges on it. Continue it with `/workflow-resume <run id>`, which keeps every reviewer that finished and runs the rest at the same scale, base and provider. **With `shortVotes` above 0, start it again in full instead**: a finished reviewer left out a claim, and a resume keeps that answer. Neither is a second swarm: the flag bought one review, and that review has not arrived. When a usage limit caused it, wait for the limit to reset first. When it is incomplete a second time, stop and ask the user.

**Report `failedLenses` before any finding.** Each lens it names died, so nothing was checked from that angle. For a Codex review, give the reason from its `FAILED` line in `<run dir>/progress.log`.

**From two results, make one list.** Include every confirmed finding from each. Show a defect both raised once, naming both providers. Do not discount a finding only one raised: it survived its own skeptic panel. Name the provider beside each finding here, and never in a comment on the merge request.

When the workflow returns, read `journal.jsonl` semantics from the returned object — do **not** invent findings. Present the confirmed findings to the user, ranked most-severe first. For each:

- A header line: `[SEVERITY] path/to/file.ext:line — one-sentence summary` (make the `file:line` a clickable markdown link).
- The concrete **failure scenario**.
- **Every** lens in `lenses`, and the verification vote — e.g. "confirmed 3/3; raised independently by correctness, concurrency, edge-cases, regressions and tests". A finding several lenses reached on their own is stronger evidence than one lens's, and `lenses` is the only place that signal now lives: the swarm verifies each location once, so naming a single lens where five raised it throws the agreement away. **`lenses` holds the lenses whose claims were upheld, not everyone who spoke** — a lens whose own claim the panel refuted is not evidence for the one that survived.
- **`claims` carries a verdict per claim, and the entry is headlined by the highest-severity one that was upheld.** Read it before writing the finding up: a refuted claim sitting beside an upheld one at the same line is a *different defect that is not there*, and reporting its wording would be reporting something the panel disproved. Where a refuted claim is interesting — two lenses contradicting each other on one line — say so in a sentence; its reasons are in that claim's `refutations`, and the upheld claim's are in `grounds`.

Then a short summary line built from the returned counts: how many lenses ran, `candidates` raised, `collapsed` folded into a location another lens had already reported, `clusters` locations actually verified, and how many survived adversarial verification (the noise the swarm filtered out is a feature — say so). If **nothing** was confirmed, state that clearly and mention which lenses ran, so the user knows the review was thorough rather than skipped.

**Group confirmed findings that sit within a few lines of each other in one file.** The swarm collapses candidates on an exact `file:line` match and deliberately goes no wider. Within a line it is safe, because each claim keeps its own verdict; across lines it would not be, because the cluster is what each verdict is attached to, and three findings three lines apart may be one defect described three times or three separate defects. Deciding that needs the file open, which the swarm cannot do and you can. Present such a group under one heading listing each line, rather than as separate discoveries, and say that is what you did.

**Check `unverified` too, and never read it as a clean result.** A location listed there holds a claim that no majority of its skeptics settled — agents on its panel died, or ballots skipped that claim — so the claim is neither confirmed nor refuted, and nothing else covered it. Name those locations, and do not settle them yourself; silence from a dead panel is the one failure that looks exactly like a defect that was not there.

**Check `discarded` before you report anything.** If it is non-zero, reviewers strayed outside the diff, and `discardedFiles` names where they went. Say so plainly and up front — and if `discarded` is a large share of `candidates`, do not present the run as a clean review at all. "Zero confirmed findings" and "the swarm never looked at the right file" produce the same empty list and mean opposite things; conflating them tells the user their change is safe when it is merely unexamined. In that case, say the review did not happen, and offer to review a small diff directly yourself rather than re-running a fleet.

**Read the confirmed findings against EACH OTHER before presenting them.** A panel sees only the locations in one file, so two confirmed findings in different files can be mutually exclusive: one says a config value is ignored, another says it changes behavior elsewhere. For such a pair, verify the load-bearing mechanism yourself (read the library source, run the command), report the one the code supports, and say plainly that the other's mechanism is wrong. Group facets of one defect under it. Where finding B is a consequence of finding A, say so instead of counting it as independent evidence.

**In an infrastructure-as-code repo, never let a finding treat `origin/main` as the deployed state.** Applied state is whatever was last *applied*, and in an Atlantis-style apply-before-merge shop that includes unmerged branches. A diff that re-synchronises the repo with applied state then reads as a destructive migration, and every skeptic confirms it. The tell is a cluster of findings on one resource about `for_each` keys, resource renames or `moved` blocks. Before reporting any of them, check whether the change is already live:

```bash
git log -1 --format=%B <the commit that introduced it>     # authors often say "already applied"
git branch -r --contains <sibling-branch>                   # unmerged but applied is the trap
git diff HEAD <sibling-branch> -- <module path>             # empty = this diff is a no-op overlay
```

Then confirm against the provider, not the repo — `gcloud ... list`, `terraform state list`, or the Atlantis plan on the MR. If you cannot reach the provider (expired credentials, no MR yet), say the premise is **unverified** and name the one artifact that settles it. Do not present the cluster as confirmed defects, and do not silently drop it either.

**When findings agree on a premise that lives in ANOTHER repo, check that repo is current before believing any of them.** Reviewers of a config-only repo read the engine in a sibling checkout, and a sibling behind `origin/main` is authoritative-looking and out of date. The tell is unanimity on a mechanism the diff itself does not contain. Before writing a single finding into the report:

```bash
git -C <sibling-repo> fetch origin --quiet
git -C <sibling-repo> merge-base --is-ancestor <fix-sha> HEAD; echo "in local tree: exit=$?"
```

A non-zero exit means the reviewers read pre-fix code and the findings are void. Then **prove the current behavior by executing it**: run the test covering the claimed exploit against `origin/main` in a throwaway worktree. Report the run output, not your reasoning about it.

Do not fix anything in this step — this skill reviews, it does not edit.

**This is a hard stop.** Reproducing a finding is legitimate: mutate a file, run the test, restore it. Never let the fix follow in the same turn. In this step you may not call Edit or Write on any file in the diff, however obvious the fix. The fixes go in Step 6 as an *offer*, and the user picks.

**Check the branch state before reporting, and put it in the report.** Run `git log --oneline -1`, `git status --porcelain`, and `git ls-remote --heads origin <branch>`. The work may have been committed and pushed while the swarm ran. When the branch is pushed, say so in the report and frame every offered fix as a follow-up commit on an open MR, never as an edit to pending work.

## Step 4b: Pin the Line Numbers (Incoming mode)

Findings carry `line` as the reviewer's **best estimate** in the new file. That is good enough for a report the user reads with the code open, and not good enough for a review comment, where a wrong anchor sends the author to an unrelated line and spends your credibility on the way. Pin every finding you intend to hand over.

For each file that has findings, print the changed ranges in new-file coordinates. `<REVIEW_WT>` and `<base sha>` are the two literals Step 1b wrote down — this step runs in the same session and the same mode, so it inherits that step's rule rather than restating it: the path goes in as a literal because shell state does not survive between calls, and it is reached with `git -C` rather than a `cd` because a `cd` into the review worktree is undone the moment the call returns. **When Codex reviewed, `<base sha>` here is the `mergeBase` in `<run dir>/result.json`.** The runner finds its own merge base, and a fetch after Step 1b can move it.

```bash
git -C '<REVIEW_WT>' --no-pager diff --unified=0 --no-color --no-ext-diff --no-textconv --no-relative --ignore-submodules=untracked --src-prefix=a/ --dst-prefix=b/ --submodule=short <base sha> HEAD -- '<file>' | grep '^@@'
```

`@@ -a,b +c,d @@` means the new file changed at lines `c` through `c + d - 1`. **When the count is 1 git omits it** — `@@ -5 +5 @@` is a one-line change at line 5, not a malformed header, and reading it as `d = 0` puts the anchor a line early on every single-line fix.

Then, per finding:

1. `Read` the file around the estimated line and find the exact line the finding is about — the specific statement named in the summary, not the function that contains it.
2. **Inside a changed range** → a line comment. Record the exact new-file line, plus a 2–5 line span to highlight when the defect spans a block rather than a statement.
3. **Outside every changed range** → the finding is about code this diff exposes but does not touch. It becomes a file-level comment naming the file and function. Do not invent a line anchor for it, and expect the author to push back on scope — say in the comment why the diff makes it live now.
4. **Cannot be located at all** → the finding is vaguer than it looked. Drop it from the comment pack, keep it in the report, and say which ones you dropped and why.

Never emit an anchor you have not opened the file and confirmed. "Somewhere around line 120" is worse than no line number, because the author will go to line 120.

## Step 5: Produce the Review Comment Pack (Incoming mode)

The Step 4 report is written for the user. The comment pack is written for **the author of the change**, in the user's voice, to be pasted into MR threads by hand. Those are different documents for different readers, and the second is not a reformatting of the first — write it fresh.

Print the pack after the report under its own heading, one fenced block per comment so each is a clean copy-paste. Order by file, then by line, which is the order the user will walk the diff. Group into three sections:

- **Blocking** — should be fixed before merge.
- **Worth raising** — real, but the author may reasonably disagree or defer.
- **Nits** — naming, a clearer construct, a dead branch. Optional by definition. If there are more than two or three, keep the best and drop the rest; a wall of nits buries the blocking comment.

Head each entry with the anchor, outside the fence, so the user can see where it goes without opening the block:

```
**`internal/grants/apply.go:112`** · highlight 110–114 · blocking
```

Rules for the comment text itself — it will be read by somebody who did not ask for the user's opinion and cannot hear their tone:

1. **Two to four sentences.** The mechanism, then the concrete consequence. Stop there.
2. **Lead with the mechanism, not the verdict.** "A zero `cfg.Timeout` makes `deadline` fire on the first pass, so the loop exits before any retry" beats "this retry logic is broken".
3. **Ask where you are inferring intent.** If the code could be deliberate, a question gets a better answer than an assertion — "was zero meant to mean 'no timeout' here?". Never ask a question you already know the answer to; that reads as passive aggression rather than curiosity.
4. **No praise sandwich, no preamble, no sign-off.** Not "nice work overall, one small thing". The author is here for the finding.
5. **Never mention the swarm, the provider, the verification vote, the severity label, or this tool.** The comment is the user's own. Provenance in a review thread starts an argument about process instead of code.
6. **Offer a fix only when writing it is shorter than describing it** — then use a GitLab suggestion block so the author can apply it in one click. Anything larger is their call to make, not yours to design in a thread.
7. **Plain language, no shared-context assumptions.** The author may not know the subsystem the reviewer went and read.
8. **One finding per comment.** Two defects on adjacent lines are two threads, because they will get two different replies.

Close the pack with a single **summary comment** for the MR's main discussion, three sentences at most: what the change does as you understand it, whether anything blocks, and how many non-blocking notes there are. Getting the "what it does" line wrong is worth avoiding — if the swarm's picture of the change is thin, say less rather than guessing at intent.

If nothing was confirmed, the summary comment is the entire pack, and it says the review found no defects. Say that plainly rather than posting nothing: a review that ran and found nothing is information the author wants.

**Never post any of it.** The user posts these, edits them first, and decides what to drop — same rule as `fix-feedback`.

## Step 6: Offer Next Steps

After the report, offer (as plain text, not `AskUserQuestion`):
- Address the top N findings (you can implement fixes if the user picks some — fix the code and add no comments; the explanation of a fix goes in your response, not into the source). **Incoming mode:** their branch is not yours to edit — offer instead to draft the change as a suggestion block in the relevant comment.
- Re-run at a higher `scale` for an even deeper pass. **Say whether the scale actually fit this diff rather than offering the re-run blindly** — a swarm that returned nothing from a large change and one that returned nothing from a two-line fix are the same empty report and opposite recommendations. Step 2 sized the swarm off line and file counts, which cannot see a small diff that rewires something central, so name it when the coverage looked thin for what the change does. **The re-run is the user's to authorise, however thin the coverage looked** — offer it and stop there, because the invocation that reached this skill bought one swarm and a second costs the window again. That is the global `CLAUDE.md`'s rule and it outranks any reading of this bullet as a recommendation to act on.
- Dive deeper into any single finding.
- **Incoming mode:** re-run after the author pushes (a fetch and a re-checkout in the same worktree), or remove the review worktree with `git worktree remove '<REVIEW_WT>'` now that the review is posted — that path is outside the repository, and the removal was measured running from inside a worktree.

## Important Rules

1. **Never fabricate or pad findings.** Report only what the workflow confirmed. An empty result is a valid, good outcome.
2. **Review only, by default.** Do not modify code, commit, push, or touch external state. The only sanctioned edit is one the user asks for in reply to the Step 6 offer, never inferred from their having run the review at all.
3. **Findings must be diff-scoped.** Pre-existing issues outside the proposed changes are out of scope unless the diff newly exposes them.
4. **Verification is adversarial on purpose.** The skeptic panel defaults to "refuted"; that's what keeps the signal high. Don't loosen it.
5. **Report honestly.** If the diff was truncated, a lens errored, or coverage was capped, say so.
6. **Check `reviewedFiles` against the diff's own file list before reporting anything** — the count, not just the paths. A file missing from it was excluded from the scope filter: name it and read it yourself. **Also check that every finding names a file from the diff.** If the paths in `confirmed` do not match `reviewedFiles`, the run is void regardless of how good the findings look, and `discarded: 0` proves nothing on its own.
7. **Incoming branches are read-only.** Never commit, amend, push, rebase, or force anything on somebody else's branch, and never check it out over the user's working tree — it gets a detached worktree or it does not get reviewed.
8. **Never remove the review worktree unless asked.** Offer it in Step 6 and leave it alone otherwise — a re-review after the author pushes wants that worktree still there.
9. **Say which mode ran.** Every report and every pack opens by naming the branch and base it reviewed. The report names the provider beside them. A review of the wrong branch reads exactly like a review of the right one.
