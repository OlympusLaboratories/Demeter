# fix-linear: branch checkout without a worktree

Read from `fix-linear` Step 2. Use this **only** when `--branch new` is in force and the repo cannot host worktrees — it is the original single-working-tree behavior, kept as a capability fallback. Nobody selects it with a flag. Compute `DEFAULT_BRANCH` and `BASE_BRANCH` as in Step 2a and run the Step 2b checks first.

## Check the current branch

```bash
git rev-parse --abbrev-ref HEAD
```

Store as `CURRENT_BRANCH`.

**If `CURRENT_BRANCH` already matches `BRANCH_NAME`** (case-insensitive):

1. `git fetch origin <BASE_BRANCH> --quiet`
2. `git merge origin/<BASE_BRANCH> --no-edit`
3. If the merge has conflicts, stop and tell the user so they can resolve them before continuing.

**Otherwise (not on the target branch):**

1. Check for uncommitted changes. If there are any, warn the user and stop — do not switch branches with a dirty working tree.
   ```bash
   git status --porcelain
   ```
2. Fetch the latest base branch:
   ```bash
   git fetch origin <BASE_BRANCH> --quiet
   ```
3. Check if `BRANCH_NAME` already exists locally or on the remote:
   ```bash
   git branch --list <BRANCH_NAME>
   git branch -r --list origin/<BRANCH_NAME>
   ```
4. If the branch already exists (locally or remotely), check it out and merge in the latest base branch:
   ```bash
   git checkout <BRANCH_NAME>
   git merge origin/<BASE_BRANCH> --no-edit
   ```
5. If the branch does not exist, create it from the up-to-date base branch:
   ```bash
   git checkout --no-track -b <BRANCH_NAME> origin/<BASE_BRANCH>
   ```

After this step, confirm to the user which branch they are now on.

Then return to `fix-linear` Step 3.
