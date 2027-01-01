## Step 2: Choose the Branch Mode

**First decide from the ticket whether the work changes a file in any repository, and say which in one line.** A setting, a service, a tag, a document elsewhere, a check, or a ticket with only its close left changes none. Stopping, disabling or checking something that a file in a repository sets up changes none, and changing how it is set up does. A `Repo:` line that names no repository is a sign, never proof. **In doubt, the ticket needs a commit**: the plan decides again in Step 4.

**When the work changes no file, cut no branch**: do 2a, skip 2b to 2f, and open `~/.claude/skills/fix-linear/no-code.md`. Otherwise use the branch mode:

- **`new`** — cut `BRANCH_NAME` off the up-to-date `BASE_BRANCH` (2a) in its own **git worktree**. Continue at **2d**.
- **`default`** — commit straight onto the repository's default branch. Continue at **2c**.

**Nothing here runs until Step 1d has found the ticket open.** If a `completed` or `canceled` ticket surfaces after a worktree exists, stop as 1d directs and **name the worktree path so the user can remove it**. Never remove it yourself.

**No-worktree fallback.** If `git worktree list` errors, the repo cannot host worktrees: read `~/.claude/skills/fix-linear/fallback.md` and follow it in place of Steps 2d and 2e. No flag selects it.

### 2a. Determine the default branch

```bash
git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@'
```

If that fails, fall back:

```bash
git branch -r | grep -E 'origin/(main|master)$' | head -1 | sed 's@.*origin/@@'
```

Store the result as `DEFAULT_BRANCH`. **`BASE_BRANCH`, where the work starts, is that same branch**, unless Step 1d or the note in 2e names the branch of a predecessor that has not landed.

### 2b. Run the escalation checks — all three, before the first edit

Run all three even when the user passed `--branch default` explicitly. When one fires, switch to `--branch new` and **announce it in one line naming the reason** — "Escalating to a feature branch: the change touches `*.tf`" — then continue at 2d. **Escalate too when `BASE_BRANCH` is not `DEFAULT_BRANCH`**: a commit on the default branch cannot build on work that has not landed there.

**1. The change touches Terraform. This is a safety rule, not a preference.**

```bash
ls atlantis.yaml atlantis.yml 2>/dev/null
git ls-files '*.tf' '*.tfvars' | head
```

Escalate if the planned change will touch any `*.tf` or `*.tfvars` file, or if the repo carries an `atlantis.yaml` / `atlantis.yml`. Atlantis posts its plan on the **merge request**, where a human reads it before the apply, and a commit straight onto the default branch skips that review. No "it is a one-line change" makes that acceptable, and the user cannot waive it with a flag. If you cannot yet tell whether this change reaches the repo's `*.tf` files, leave the question open and settle it in the plan (Step 4) — never by starting to edit and seeing what happens.

**When this check answers yes, the run owes an apply.** Re-seed the checklist here, with every flag it was last seeded with plus `--iac`, as an update against the recorded hash:

```bash
~/.claude/scripts/run-checklist.py template <every flag the page was last seeded with> --iac \
  --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json --update <hash>
```

**`--carry` is not optional.** Without it the re-seed un-ticks everything already discharged and drops `plan_page`, every stage's repository and every step `add` put on the page. **Write to a second file and move it over**: a redirect onto the file `--carry` reads empties it first. **Pass `--stack` again if the page has stages**, with the same members, or `--carry` refuses.

**Pass `--iac` whatever `--merge` resolved to.** With `--merge` it seeds the `apply` item Step 8 in `~/.claude/skills/autopilot/apply.md` discharges; without it, it marks the hand-over as unapplied.

**Where this check left the question open for the plan**, the re-seed goes in the same batch as the plan tick at Step 4. Never pass `--iac` on a guess: an `apply` item the run never applies has to be cleared with `skipped:<reason>`.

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

**Escalation is one-way within a run.** Once a check has fired, `--branch default` is off the table even if the user restates the flag: explain why rather than complying. Only the dirty-tree check can clear: when the user commits or stashes their own work, re-run `git status --porcelain`, and `default` is available again.

**An escalation that fires once planning has begun also moves the saved `--spec` file to the new branch's name**, when this run has written one, whether it holds the answers or the approved block. Run it before 2d, while the session is still outside the worktree:

```bash
mv -f ~/.claude/pause-state/<repo>--<old branch>.spec.md \
  ~/.claude/pause-state/<repo>--<new branch>.spec.md
```

Write each `/` in both names as `-`, and name the new path in the pause state's `next_action`.

Record which checks fired, for the summary and the commit context.

### 2c. `--branch default` — work on the default branch

There is **no merge request**: say in one line that there will be nothing to review. Then confirm you are actually on the default branch:

```bash
git rev-parse --abbrev-ref HEAD
```

- **If HEAD is `DEFAULT_BRANCH`**, bring it up to date without creating a merge commit:
  ```bash
  git fetch origin <DEFAULT_BRANCH> --quiet
  git merge --ff-only origin/<DEFAULT_BRANCH>
  ```
  If the fast-forward is refused, stop and tell the user what is there — do not resolve it with a merge commit on their default branch.
- **If HEAD is some other branch**, stop and ask which they meant, and never switch branches under the user silently. If they answer "the branch I am on", continue here with that branch in place of `DEFAULT_BRANCH` — the protection check in 2b still applies to it.

Then go to Step 3. An autopilot run ends at Step 4a in `~/.claude/skills/autopilot/open.md` with a pushed default branch and no merge request.

## Next

On `--branch new`, open `~/.claude/skills/fix-linear/worktree.md` for Step 2d. On `--branch default`, open `~/.claude/skills/fix-linear/context.md` for Step 3. When the work changes no file, open `~/.claude/skills/fix-linear/no-code.md`.
