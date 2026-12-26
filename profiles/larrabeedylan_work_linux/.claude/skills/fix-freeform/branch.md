## Step 2: Choose the Branch Mode

`--branch` decides where the work lands. `new` cuts a feature branch in its own worktree; `default` commits onto the default branch, with no merge request and nothing to review. **Three conditions force `new`, and all three are checked before the first edit.**

**No-worktree fallback.** If `git worktree list` errors, the repo cannot host worktrees: read `~/.claude/skills/fix-freeform/fallback.md` and follow it in place of Step 2d. No flag selects it.

### 2a. Determine the default branch

```bash
git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@'
```

If that fails, fall back:

```bash
git branch -r | grep -E 'origin/(main|master)$' | head -1 | sed 's@.*origin/@@'
```

Store the result as `DEFAULT_BRANCH`.

### 2b. Run the escalation checks — all three, before the first edit

Run all three even when the user passed `--branch default` explicitly. When one fires, switch to `--branch new` and **announce it in one line naming the reason** — "Escalating to a feature branch: the change touches `*.tf`" — then continue at Step 2d.

**1. The change touches Terraform. This is a safety rule, not a preference.**

```bash
ls atlantis.yaml atlantis.yml 2>/dev/null
git ls-files '*.tf' '*.tfvars' | head
```

Escalate if the planned change will touch any `*.tf` or `*.tfvars` file, or if the repo carries an `atlantis.yaml` / `atlantis.yml`. Atlantis posts its plan on the **merge request**, where a human reads it before the apply, and a commit straight onto the default branch skips that review. No "it is a one-line change" makes that acceptable, and the user cannot waive it with a flag. If you cannot yet tell whether this change reaches the repo's `*.tf` files, leave the question open and settle it in the plan (Step 3) — never by starting to edit and seeing what happens. If it only turns out to be Terraform-touching mid-implementation, stop there and escalate by Step 2e.

**When this check answers yes, the run owes an apply.** Re-seed the checklist here, with every flag it was last seeded with plus `--iac`, as an update against the recorded hash:

```bash
~/.claude/scripts/run-checklist.py template <every flag the page was last seeded with> --iac \
  --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json --update <hash>
```

**`--carry` is not optional.** Without it the re-seed un-ticks everything already discharged and drops `plan_page`, every stage's repository and every step `add` put on the page. **Write to a second file and move it over**: a redirect onto the file `--carry` reads empties it first. **Pass `--stack` again if the page has stages**, with the same members, or `--carry` refuses.

**Pass `--iac` whatever `--merge` resolved to.** With `--merge` it seeds the `apply` item Step 8 in `~/.claude/skills/autopilot/apply.md` discharges; without it, it marks the hand-over as unapplied.

**The two later arrival points get the same re-seed**: Step 3, once reading the code settles an open question, and the Step 2e escalation. Never pass `--iac` on a guess: an `apply` item the run never applies has to be cleared with `skipped:<reason>`.

**2. The default branch is protected.** Detect this **before** committing.

```bash
$(~/.claude/scripts/skill-env.sh get api_script) help
```

`help` prints every subcommand the script has, each with its arguments, and needs no token. If that list includes one reporting protected refs (`protected-refs`), call it with the project path URL-encoded (`group%2Fsubgroup%2Frepo`, derived from `git remote get-url origin`) and look for `DEFAULT_BRANCH` in the result. **If the script carries no such subcommand, the call fails, or no token is configured, you cannot answer the question from here — escalate rather than guess.**

**3. The working tree already has unrelated uncommitted changes.**

```bash
git status --porcelain
```

If the tree is dirty with work that is not yours, escalate: the worktree gives you a clean tree and leaves theirs untouched. Never stash or discard it to clear this check — that is Important Rule 2.

Record which checks fired, for the summary and the commit context.

### 2c. `--branch default` — work on the default branch

No feature branch, no worktree, and **no merge request**. Confirm you are actually on the default branch:

```bash
git rev-parse --abbrev-ref HEAD
```

- **If HEAD is `DEFAULT_BRANCH`**, bring it up to date without creating a merge commit:
  ```bash
  git fetch origin <DEFAULT_BRANCH> --quiet
  git merge --ff-only origin/<DEFAULT_BRANCH>
  ```
  If the fast-forward is refused, stop and tell the user what is there — do not resolve it with a merge commit on their default branch.
- **If HEAD is some other branch**, stop and ask which they meant, and never switch branches under the user silently. If they answer "the branch I am on", continue here with that branch in place of `DEFAULT_BRANCH` — the protection check in Step 2b still applies to it.

Then go to Step 3.

### 2e. Escalating after work has already started

A check can fire late: the change turns out to touch Terraform, or a push the user tries is rejected. Nothing is lost while the commit is still local. Tell the user exactly which commits are about to move, then:

```bash
git branch <BRANCH_NAME>
git reset --keep origin/<DEFAULT_BRANCH>
git switch <BRANCH_NAME>
```

`--keep` refuses rather than destroying uncommitted work, which is the behaviour you want here. Do not run this on a branch carrying commits you did not make without naming them first.

**Then move the saved `--spec` file to the new branch's name**, when this run has written one, whether it holds the answers or the approved block:

```bash
mv -f ~/.claude/pause-state/<repo>--<old branch>.spec.md \
  ~/.claude/pause-state/<repo>--<new branch>.spec.md
```

Write each `/` in both names as `-`, and name the new path in the pause state's `next_action`.

## Next

On `--branch new`, open `~/.claude/skills/fix-freeform/worktree.md` for Step 2d. On `--branch default`, open `~/.claude/skills/fix-freeform/plan.md` for Step 3. After Step 2e, go back to the step you were in.
