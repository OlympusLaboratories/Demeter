---
name: review-kludge
description: Find the refactors worth doing in code that recent features left behind — duplicated logic, dead scaffolding, leaky abstractions — with a swarm of analysts whose proposals a panel of skeptics attacks. It launches many agents, so use it only when the user asks for a kludge, slop or refactor-opportunity review, or runs /review-kludge, optionally with a git range, a commit count or paths.
---

# Ultra-Kludge — Refactor Opportunity Swarm

Run a thorough, multi-agent **adversarial refactoring review** of the code that recent large features left behind. Features added incrementally — especially when vibe-coding or bolting on capability without an overarching architecture — accumulate **kludge and AI-slop**: duplicated logic, divergent implementations of the same idea, over-complex control flow, dead scaffolding, leaky abstractions. Often the *ideal* pattern only becomes clear after several features exist, and the earlier code never got refactored to match.

This skill finds that accumulated debt and proposes concrete refactors toward the pattern that has since emerged. A swarm of agents analyzes each feature area, a synthesizer distills the emergent architecture and cross-cutting cleanups, and a panel of skeptics attacks every proposal — so what survives is genuinely simpler, behavior-preserving, and worth the churn (not refactoring for its own sake).

The history behind its rules is in Demeter's `docs/rationale/swarm-skills.md`; read it before changing a rule here.

**Parameter:** `$ARGUMENTS` — optional. Narrows what to review. Any of:
- a git range (e.g. `main~50..HEAD`) → review what changed there;
- a number `N` → the last `N` commits;
- a path or paths (e.g. `src/billing src/api`) → review those areas;
- a free-text feature name (e.g. `checkout flow`) → locate its code and review it.
If omitted, the skill auto-detects the recently churned "large features" from git history.

This skill reviews the code **as it currently stands** — history only tells it *where* the recent features live. It uses the **Workflow** tool to orchestrate the swarm; invoking it is an explicit opt-in to multi-agent orchestration, so proceed without asking, but respect the scaling rules so the run stays proportional to the scope.

> **Preflight.** Before Step 3, run `ToolSearch` with `select:Workflow`; it is not provisioned in every session. If it finds nothing, do **not** abort and do **not** claim the run cannot happen: Read [`fallback.md`](fallback.md) beside this file and run the same pipeline with the **Agent** tool.

## Step 1: Determine the Review Scope

Figure out which "recent large features" to review. Run git with the Bash tool.

> **This step resolves no default branch.** Nothing here ever read the value, because every scope is a history window or a set of paths. Measured from inside a worktree, the old three-statement block was refused as *too complex to verify that it stays inside the worktree*. Do not reinstate it.

Then pick the scope from `$ARGUMENTS`:

- **A git range** (contains `..`): use it directly as the window.
- **A number `N`**: window is `HEAD~N..HEAD`.
- **Path(s)**: review those paths at their current state; use history only to summarize what recently changed there.
- **Free-text feature**: use `git log --oneline --grep`, `Grep`, and `Glob` to locate the files that implement it.
- **Nothing**: auto-detect. Default window is the last ~30 days (fall back to the last ~30 commits if that's empty). Rank churn by directory to find the biggest recent feature areas:

```bash
# Aggregate changed-line churn per top-level-ish directory over the window.
git log --since="30 days ago" --numstat --pretty=tformat: -- . \
  | awk 'NF==3 { added=$(NF-2); deleted=$(NF-1); path=$NF;
                 n=split(path, p, "/"); dir=(n>=2 ? p[1]"/"p[2] : p[1]);
                 if (added=="-") added=0; if (deleted=="-") deleted=0;
                 churn[dir]+=added+deleted }
         END { for (d in churn) print churn[d], d }' \
  | sort -rn | head -20
```

Also capture, for context, the recent feature-ish commit subjects:

```bash
git log --since="30 days ago" --oneline --no-merges | head -40
```

## Step 2: Build the Feature Map

Turn the raw churn into a small set of **coherent feature areas** — don't just pass raw directories. Use judgment (read the tree, group related modules) to produce 3–8 areas, each large enough to be worth reviewing. For each area collect:
- **name** — a short human label (e.g. `checkout`, `ingestion-pipeline`).
- **paths** — the files/dirs that make up the area.
- **summary** — 1–2 sentences on what recently landed there and why it's a candidate for accumulated kludge (from the commit subjects / your reading).

Skip areas that are trivial, generated, or vendored. If the user narrowed the scope, honor it — the areas come from within that scope only.

Briefly tell the user the areas you'll review before launching.

## Step 3: Run the Refactor Swarm

Size the swarm to the scope:

| Scope | `scale` | Skeptics on the critique panel |
|---|---|---|
| Small (1–2 areas) | `1` | 3 |
| Medium (3–5 areas) | `2` | 3 |
| Large (6+ areas / "be exhaustive") | `3` | 5 |

Call the **Workflow** tool with `scriptPath` set to this skill's `workflow.js`. The tool does not expand `~`, so resolve the absolute path first:

```bash
echo "$HOME/.claude/skills/review-kludge/workflow.js"
```

Pass `args` as a JSON object:

```json
{ "scopeDescription": "<what you're reviewing + the window>", "repoRoot": "<REPO_ROOT>", "areas": [ { "name": "checkout", "paths": "src/checkout, src/api/checkout.ts", "summary": "..." } ], "scale": <1|2|3> }
```

**`repoRoot` is the absolute path of the checkout the agents will read, and it is what lets their write prohibition name a tree rather than gesture at one.** Read it in a call of its own and write the literal into `args`:

```bash
git rev-parse --show-toplevel
```

Print it; never capture it into a shell variable, which the worktree isolation guard refuses. It sits in this step because `tests/check-review-kludge-git-shape.py` holds Step 1 to resolving no git value. Omitting the key is not fatal, because the prohibition still names the checkout in words. Pass it anyway.

**The critique panel is batched, not per-proposal.** Each skeptic votes on every consolidated proposal, because only a skeptic holding the whole list can see two proposals that contradict, collide in one file, or repeat each other.

**Never point `scriptPath` at a Workflow snapshot, and never pass `resumeFromRunId` yourself.** A snapshot replays whatever version of this pipeline was current when it was taken. To rescue a run killed by a spend limit, use `/workflow-resume`: it pairs `resumeFromRunId` with this live `workflow.js`.

## Step 3b: Surface the Run ID for `wfwatch`

In the turn that launches the workflow, print the real `runId` from the tool result, verbatim, with the command that watches it:

```
🧹 review-kludge swarm launched — run ID: wf_ab12cd34
   Watch it live in another terminal:  wfwatch wf_ab12cd34
   One-shot snapshot instead:          wfwatch wf_ab12cd34 --once
```

Also say that the Patterns phase is one long turn with no intermediate output: minutes of silence there is the expected shape, not a stall.

Then end your turn. Do not wait, poll, sleep, `Monitor`, `TaskOutput` or `ScheduleWakeup`; answer other prompts normally. The completion notification is the only thing that resumes this skill, at Step 4.

## Step 3c: Fallback when the Workflow tool isn't available

If the preflight found no `Workflow` tool, Read [`fallback.md`](fallback.md) and follow it in place of Steps 3 and 3b.

## Step 4: Present the Refactor Report

When the workflow returns, present its results — do **not** invent proposals.

Lead with the **emergent patterns** the synthesizer found (a short paragraph or bullet list): the conventions the code is converging toward, and where it diverges. This frames the refactors.

Then list the surviving **refactor proposals**, ranked highest-impact/lowest-risk first. For each:
- A header: `P<nn> [IMPACT · risk · effort] Title — area`. Keep the id: a skeptic's concern may drop one proposal by naming another, and the reference is unreadable if the ids are stripped.
- **Problem** — the kludge and why it costs maintainers.
- **Move toward** — the ideal pattern.
- **Refactor** — the concrete steps, with `file:line` locations as clickable links.
- The critique vote (e.g. "kept 3/3").

Close with a one-line summary: areas reviewed, raw proposals raised, how many survived adversarial critique (the churn-for-churn and over-engineering the panel filtered out is a feature — say so). If nothing survived, say so plainly and note the areas reviewed — clean code is a valid result.

**If `underVoted` came back above zero, name it in that line.** Part of the panel never voted on those proposals, so their drop is not a verdict. It is the one way this pipeline reports a thin result that looks like a clean codebase.

**If `synthesisFailed` came back true, lead with it and never present the run as clean.** The consolidation produced nothing, so the proposals below are the **raw, un-merged, un-deduplicated** list, and one refactor may appear under several ids. Recommend re-running, at a narrower scope or a lower `scale` if the area count was large.

**Read `patterns` on its own, because `synthesisFailed` does not cover it.** The stage emits `patterns` first, so a failed consolidation often still carries real patterns: present them as a healthy run would, and say only the consolidation failed. An empty `patterns` means the stage produced none, not that the code has none.

**If `unmaterialized` came back above zero, name it.** Those consolidated entries had no title, problem or refactor. An entry with `ref_ids` is recovered by the orphan backfill, but a referenceless one is lost and is not in the list below.

**If `orphans` came back above zero, name the count in the summary line.** Those raw proposals were carried through unreferenced rather than dropped. A handful is ordinary. A number close to `raw` means the synthesis barely consolidated anything, even though `synthesisFailed` is false.

Do not refactor anything in this step — this skill reviews and proposes, it does not edit.

## Step 5: Offer Next Steps

After the report, offer (as plain text, not `AskUserQuestion`):
- Implement one or more of the proposals (you can do the refactor if the user picks some — smallest-risk first). Add no comments while refactoring: no note marking an extracted helper, a converged pattern, or what the old shape was. A refactor's whole claim is that the code now reads for itself.
- Re-run at a higher `scale`, or on a specific area, for a deeper pass.
- Dive deeper into any single proposal (show the full before/after shape).

## Important Rules

1. **Behavior-preserving by default.** Refactors should not change observable behavior. If a proposal can't avoid it, that must be called out explicitly, not buried.
2. **No refactoring for its own sake.** Reject churn-for-churn, speculative generality, and premature abstraction — the critique panel enforces this; honor it when presenting.
3. **Converge on emergent patterns, don't invent.** Prefer the best pattern already present in the codebase over a novel architecture.
4. **Scope to recent features.** Review the areas identified in Steps 1–2. Don't sprawl into unrelated subsystems.
5. **Review only, by default.** Do not modify code, commit, push, or touch external state unless the user explicitly asks in Step 5.
6. **Never fabricate or pad.** Report only what survived critique. "Nothing worth changing" is a valid, good outcome.
7. **Report honestly.** If scope detection was uncertain, an area was skipped, or a stage errored, say so.
